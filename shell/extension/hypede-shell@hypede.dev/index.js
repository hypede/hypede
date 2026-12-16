// Index

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import {gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

import {getFileIndex, normalize} from './filesearch.js';

const MAX_RESULTS = 60;
const N_ = s => s;
const FILTERS = [
    {id: 'all', label: N_('All'), icon: 'edit-find-symbolic'},
    {id: 'docs', label: N_('Documents'), icon: 'x-office-document-symbolic',
        ext: ['pdf', 'doc', 'docx', 'odt', 'rtf', 'txt', 'md', 'xls', 'xlsx', 'ods', 'csv', 'ppt', 'pptx', 'odp', 'epub']},
    {id: 'images', label: N_('Images'), icon: 'image-x-generic-symbolic',
        ext: ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg', 'bmp', 'tif', 'tiff', 'heic', 'avif', 'jxl', 'raw', 'xcf', 'kra']},
    {id: 'music', label: N_('Music'), icon: 'audio-x-generic-symbolic',
        ext: ['mp3', 'flac', 'ogg', 'oga', 'opus', 'wav', 'm4a', 'aac', 'wma']},
    {id: 'video', label: N_('Videos'), icon: 'video-x-generic-symbolic',
        ext: ['mp4', 'mkv', 'webm', 'avi', 'mov', 'wmv', 'm4v', 'flv']},
    {id: 'archives', label: N_('Archives'), icon: 'package-x-generic-symbolic',
        ext: ['zip', 'rar', '7z', 'tar', 'gz', 'xz', 'zst', 'bz2', 'iso', 'appimage', 'deb', 'rpm', 'exe', 'msi']},
    {id: 'folders', label: N_('Folders'), icon: 'folder-symbolic', folders: true},
];

function extension(path) {
    const name = GLib.path_get_basename(path);
    const dot = name.lastIndexOf('.');
    return dot > 0 ? name.slice(dot + 1).toLowerCase() : '';
}

function matches(filter, result) {
    if (filter.folders)
        return result.isDir;
    if (filter.ext)
        return !result.isDir && filter.ext.includes(extension(result.path));
    return true;
}

// Коробка с детьми
function box(params, children) {
    const layout = new St.BoxLayout(params);
    for (const child of children)
        layout.add_child(child);
    return layout;
}

function iconFor(result) {
    if (result.isDir)
        return Gio.ThemedIcon.new('folder');
    const [type] = Gio.content_type_guess(result.path, null);
    return Gio.content_type_get_icon(type);
}

const IndexDialog = GObject.registerClass(
class IndexDialog extends ModalDialog.ModalDialog {
    _init() {
        super._init({styleClass: 'hypede-index', destroyOnClose: true});
        this._filter = FILTERS[0];
        this._rows = [];
        this._selected = -1;

        this._entry = new St.Entry({
            style_class: 'hypede-index-entry',
            hint_text: _('Search files…'),
            can_focus: true,
            x_expand: true,
            primary_icon: new St.Icon({icon_name: 'edit-find-symbolic', style_class: 'hypede-index-entry-icon'}),
        });
        this._entry.clutter_text.connect('text-changed', () => this._search());
        this._entry.clutter_text.connect('key-press-event', (_t, event) => this._onKey(event));
        this.contentLayout.add_child(this._entry);

        const chips = new St.BoxLayout({style_class: 'hypede-index-chips'});
        this._chips = FILTERS.map(filter => {
            const chip = new St.Button({
                style_class: 'hypede-index-chip',
                toggle_mode: true,
                checked: filter === this._filter,
                can_focus: true,
                child: box({}, [new St.Icon({icon_name: filter.icon, style_class: 'hypede-index-chip-icon'}),
                    new St.Label({text: _(filter.label), y_align: Clutter.ActorAlign.CENTER})]),
            });
            chip.connect('clicked', () => this._setFilter(filter));
            chips.add_child(chip);
            return chip;
        });
        this.contentLayout.add_child(chips);

        this._list = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'hypede-index-list'});
        this._scroll = new St.ScrollView({
            style_class: 'hypede-index-scroll',
            child: this._list,
            hscrollbar_policy: St.PolicyType.NEVER,
            x_expand: true,
        });
        this.contentLayout.add_child(this._scroll);
        this._status = new St.Label({style_class: 'hypede-index-status'});
        this.contentLayout.add_child(this._status);

        getFileIndex().refresh();
        this._search();
    }

    open() {
        const opened = super.open();
        global.stage.set_key_focus(this._entry);
        return opened;
    }

    _setFilter(filter) {
        this._filter = filter;
        this._chips.forEach((chip, i) => (chip.checked = FILTERS[i] === filter));
        this._search();
        global.stage.set_key_focus(this._entry);
    }

    _search() {
        const query = normalize(this._entry.get_text().trim());
        this._list.destroy_all_children();
        this._rows = [];
        this._selected = -1;
        if (!query) {
            this._status.text = _('Type a file or folder name');
            return;
        }
        const results = getFileIndex().search(query, MAX_RESULTS * 4)
            .filter(result => matches(this._filter, result)).slice(0, MAX_RESULTS);
        const home = GLib.get_home_dir();
        for (const result of results) {
            const name = GLib.path_get_basename(result.path);
            const folder = GLib.path_get_dirname(result.path).replace(home, '~');
            const row = new St.Button({
                style_class: 'hypede-index-row',
                can_focus: true,
                x_expand: true,
                child: box({}, [
                    new St.Icon({gicon: iconFor(result), style_class: 'hypede-index-row-icon'}),
                    box({orientation: Clutter.Orientation.VERTICAL, y_align: Clutter.ActorAlign.CENTER}, [
                        new St.Label({text: name, style_class: 'hypede-index-row-name'}),
                        new St.Label({text: folder, style_class: 'hypede-index-row-path'}),
                    ]),
                ]),
            });
            row.connect('clicked', () => this._open(result, false));
            this._list.add_child(row);
            this._rows.push({row, result});
        }
        this._status.text = results.length ? _('Enter — open, Ctrl+Enter — show in folder') : _('Nothing found');
        this._select(results.length ? 0 : -1);
    }

    _select(i) {
        this._rows[this._selected]?.row.remove_style_pseudo_class('selected');
        this._selected = i;
        const row = this._rows[i]?.row;
        if (!row)
            return;
        row.add_style_pseudo_class('selected');
        const adjustment = this._scroll.vadjustment;
        const box = row.get_allocation_box();
        if (box.y1 < adjustment.value)
            adjustment.value = box.y1;
        else if (box.y2 > adjustment.value + adjustment.page_size)
            adjustment.value = box.y2 - adjustment.page_size;
    }

    _onKey(event) {
        const key = event.get_key_symbol();
        if (key === Clutter.KEY_Down || key === Clutter.KEY_Up) {
            if (this._rows.length)
                this._select((this._selected + (key === Clutter.KEY_Down ? 1 : -1) + this._rows.length) % this._rows.length);
            return Clutter.EVENT_STOP;
        }
        if (key === Clutter.KEY_Return || key === Clutter.KEY_KP_Enter) {
            const item = this._rows[this._selected];
            if (item)
                this._open(item.result, (event.get_state() & Clutter.ModifierType.CONTROL_MASK) !== 0);
            return Clutter.EVENT_STOP;
        }
        return Clutter.EVENT_PROPAGATE;
    }

    _open(result, inFolder) {
        const file = Gio.File.new_for_path(result.path);
        const context = global.create_app_launch_context(0, -1);
        try {
            if (inFolder) {
                Gio.DBus.session.call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1',
                    'org.freedesktop.FileManager1', 'ShowItems',
                    new GLib.Variant('(ass)', [[file.get_uri()], '']), null, Gio.DBusCallFlags.NONE, -1, null, null);
            } else {
                Gio.AppInfo.launch_default_for_uri(file.get_uri(), context);
            }
        } catch (e) {
            Main.notifyError(_('Could not open the file'), e.message);
        }
        this.close();
    }
});

export class FileIndexSearch {
    constructor(settings) {
        Main.wm.addKeybinding('file-index', settings, Meta.KeyBindingFlags.NONE,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW, () => this.open());
    }

    open() {
        if (this._dialog)
            return;
        this._dialog = new IndexDialog();
        this._dialog.connect('destroy', () => (this._dialog = null));
        this._dialog.open();
    }

    destroy() {
        Main.wm.removeKeybinding('file-index');
        this._dialog?.close();
    }
}
