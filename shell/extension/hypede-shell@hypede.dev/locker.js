// Экран блокировки без GDM

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ScreenShield from 'resource:///org/gnome/shell/ui/screenShield.js';
import * as Signals from 'resource:///org/gnome/shell/misc/signals.js';
import * as SystemActions from 'resource:///org/gnome/shell/misc/systemActions.js';
import {InjectionManager, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const AUTH_HELPER = '/usr/lib/hypede/hypede-auth';
const PASSWORD_SERVICE_NAME = 'gdm-password';

// Экран блокировки создаётся один раз за сеанс
let fallbackShield = null;

// То, что GNOME ждёт от Gdm.UserVerifierProxy, но через hypede-auth
class PamVerifier extends Signals.EventEmitter {
    constructor() {
        super();
        this._connection = new Signals.EventEmitter();
        this._process = null;
    }

    get_connection() {
        return this._connection;
    }

    async call_begin_verification_for_user(serviceName, _userName, cancellable) {
        if (serviceName !== PASSWORD_SERVICE_NAME) {
            this.emit('service-unavailable', serviceName, null);
            return;
        }
        this._stop();
        const process = Gio.Subprocess.new([AUTH_HELPER],
            Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE);
        this._process = process;
        this._service = serviceName;
        this._stdin = process.get_stdin_pipe();
        this._stdout = new Gio.DataInputStream({base_stream: process.get_stdout_pipe()});
        cancellable?.connect(() => this._stop());
        this.emit('conversation-started', serviceName);
        this._readLoop(process).catch(e => {
            if (!e.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                logError(e, 'HypeDE: ошибка проверки пароля');
        });
    }

    async _readLoop(process) {
        const service = this._service;
        let finished = false;
        while (this._process === process) {
            // eslint-disable-next-line no-await-in-loop
            const [line] = await this._stdout.read_line_async(GLib.PRIORITY_DEFAULT, null);
            if (this._process !== process)
                return;
            if (line === null)
                break;
            const text = new TextDecoder().decode(line);
            const space = text.indexOf(' ');
            const kind = space < 0 ? text : text.slice(0, space);
            const message = space < 0 ? '' : text.slice(space + 1);
            switch (kind) {
            case 'SECRET':
                this.emit('secret-info-query', service, message || _('Password'));
                break;
            case 'QUERY':
                this.emit('info-query', service, message);
                break;
            case 'INFO':
                this.emit('info', service, message);
                break;
            case 'ERROR':
                this.emit('problem', service, message);
                break;
            case 'OK':
                finished = true;
                this._process = null;
                this.emit('verification-complete', service);
                fallbackShield?.deactivate(true);
                return;
            case 'FAIL':
                finished = true;
                break;
            }
            if (finished)
                break;
        }
        if (this._process !== process)
            return;
        this._process = null;
        this.emit('problem', service, _('Sorry, that didn’t work. Please try again.'));
        this.emit('conversation-stopped', service);
    }

    // Вход без имени пользователя
    call_begin_verification(serviceName, cancellable) {
        return this.call_begin_verification_for_user(serviceName, GLib.get_user_name(), cancellable);
    }

    // GNOME 51 ждёт промис, GNOME 48–50
    async call_answer_query(serviceName, answer, _cancellable, _callback) {
        if (!this._process || serviceName !== this._service)
            return;
        const bytes = new TextEncoder().encode(`${answer}\n`);
        this._stdin.write_all_async(bytes, GLib.PRIORITY_DEFAULT, null, (stream, res) => {
            try {
                stream.write_all_finish(res);
            } catch (e) {
                logError(e, 'HypeDE: не удалось передать пароль');
            }
        });
    }

    call_cancel_sync() {
        this._stop();
    }

    _stop() {
        const process = this._process;
        this._process = null;
        process?.force_exit();
    }
}

// Ставится один раз за сеанс и не снимается
const injections = new InjectionManager();

// Проверка пароля — через hypede-auth вместо GDM
function hasResource(path) {
    try {
        Gio.resources_get_info(path, Gio.ResourceLookupFlags.NONE);
        return true;
    } catch {
        return false;
    }
}

async function redirectVerifier() {
    if (hasResource('/org/gnome/shell/gdm/userVerifier.js')) {
        const {ShellUserVerifier} = await import('resource:///org/gnome/shell/gdm/userVerifier.js');
        injections.overrideMethod(ShellUserVerifier.prototype, '_getUserVerifierProxies',
            () => async function () {
                return {userVerifier: new PamVerifier()};
            });
        return;
    }
    const {ShellUserVerifier} = await import('resource:///org/gnome/shell/gdm/util.js');
    for (const method of ['_openReauthenticationChannel', '_getUserVerifier']) {
        injections.overrideMethod(ShellUserVerifier.prototype, method,
            () => function () {
                this._clearUserVerifier();
                this._userVerifier = new PamVerifier();
                this._userVerifierChoiceList = null;
                this.reauthenticating = true;
                this._connectSignals();
                this._beginVerification();
                this._hold.release();
            });
    }
}

export function setupLocker() {
    if (fallbackShield || Main.screenShield ||
        !GLib.file_test(AUTH_HELPER, GLib.FileTest.IS_EXECUTABLE))
        return;

    redirectVerifier().catch(e => logError(e, 'HypeDE: проверка пароля без GDM недоступна'));

    try {
        fallbackShield = new ScreenShield.ScreenShield();
    } catch (e) {
        logError(e, 'HypeDE: не удалось создать экран блокировки');
        return;
    }

    try {
        GLib.file_set_contents(`${global.userdatadir}/lock-warning-shown`, '');
    } catch {
    }

    const actions = SystemActions.getDefault();
    const shield = fallbackShield;
    injections.overrideMethod(actions, '_updateLockScreen', () => function () {
        const showLock = !Main.sessionMode.isLocked && !Main.sessionMode.isGreeter;
        const allowed = !this._lockdownSettings.get_boolean('disable-lock-screen');
        this._actions.get('lock-screen').available = showLock && allowed;
        this.notify('can-lock-screen');
    });
    injections.overrideMethod(actions, 'activateLockScreen', () => function () {
        if (this._actions.get('lock-screen').available)
            shield.lock(true);
    });
    actions._updateLockScreen();
}

// Экран блокировки GNOME или созданный HypeDE
export function getShield() {
    return Main.screenShield ?? fallbackShield;
}
