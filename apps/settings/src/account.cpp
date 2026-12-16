#include "account.h"

#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusObjectPath>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDBusVariant>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QImage>
#include <QImageReader>
#include <QSet>
#include <QSettings>
#include <QStandardPaths>

#include <pwd.h>
#include <unistd.h>

namespace
{

const QString kAccounts = QStringLiteral("org.freedesktop.Accounts");
const QString kUser = QStringLiteral("org.freedesktop.Accounts.User");
constexpr int kSide = 512;
// Предел AccountsService — 1 МБ
constexpr qint64 kMaxBytes = 900 * 1024;

QVariant userProperty(const QString &path, const QString &name)
{
    QDBusMessage message = QDBusMessage::createMethodCall(kAccounts, path,
                                                          QStringLiteral("org.freedesktop.DBus.Properties"),
                                                          QStringLiteral("Get"));
    message << kUser << name;
    const QDBusMessage reply = QDBusConnection::systemBus().call(message, QDBus::Block, 1500);
    if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().isEmpty())
        return {};
    return reply.arguments().constFirst().value<QDBusVariant>().variant();
}

QSettings store()
{
    return QSettings(QStringLiteral("hypede"), QStringLiteral("settings"));
}

}

Account::Account(QObject *parent)
    : QObject(parent)
{
    QDBusMessage message = QDBusMessage::createMethodCall(kAccounts, QStringLiteral("/org/freedesktop/Accounts"),
                                                          kAccounts, QStringLiteral("FindUserById"));
    message << qlonglong(getuid());
    const QDBusMessage reply = QDBusConnection::systemBus().call(message, QDBus::Block, 1500);
    if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().isEmpty())
        return;
    m_path = reply.arguments().constFirst().value<QDBusObjectPath>().path();
    m_choice = store().value(QStringLiteral("account/picture")).toString();
    QDBusConnection::systemBus().connect(kAccounts, m_path, kUser, QStringLiteral("Changed"), this, SLOT(read()));
    read();
}

Account *Account::create(QQmlEngine *, QJSEngine *)
{
    static Account *account = new Account();
    QJSEngine::setObjectOwnership(account, QJSEngine::CppOwnership);
    return account;
}

QString Account::login() const
{
    const passwd *entry = getpwuid(getuid());
    return entry ? QString::fromLocal8Bit(entry->pw_name) : QString::fromLocal8Bit(qgetenv("USER"));
}

void Account::read()
{
    if (m_path.isEmpty())
        return;
    m_realName = userProperty(m_path, QStringLiteral("RealName")).toString();
    const QString icon = userProperty(m_path, QStringLiteral("IconFile")).toString();
    const QFileInfo info(icon);
    m_picture = !icon.isEmpty() && info.isFile() && info.size() > 0
        ? QUrl::fromLocalFile(icon).toString() + QStringLiteral("?%1").arg(++m_revision)
        : QString();
    Q_EMIT changed();
}

QStringList Account::builtins() const
{
    QStringList dirs;
    const QByteArray devDir = qgetenv("HYPEDE_AVATAR_DIR");
    if (!devDir.isEmpty())
        dirs << QString::fromLocal8Bit(devDir);
    dirs << QStringLiteral(HYPEDE_DATADIR "/avatars");

    const QList<QByteArray> readable = QImageReader::supportedImageFormats();
    QStringList filters;
    for (const char *ext : {"png", "jpg", "jpeg", "svg", "webp"}) {
        if (readable.contains(QByteArray(ext)))
            filters << QStringLiteral("*.") + QLatin1String(ext);
    }
    QStringList result;
    QSet<QString> names;
    for (const QString &dir : std::as_const(dirs)) {
        for (const QFileInfo &info : QDir(dir).entryInfoList(filters, QDir::Files, QDir::Name)) {
            const QString path = info.canonicalFilePath();
            if (path.isEmpty() || names.contains(info.fileName()))
                continue;
            names.insert(info.fileName());
            result << path;
        }
    }
    return result;
}

bool Account::setPicture(const QUrl &file)
{
    if (m_path.isEmpty())
        return false;
    const QString source = file.isLocalFile() ? file.toLocalFile() : file.toString();
    QImageReader reader(source);
    reader.setAutoTransform(true);
    if (reader.format() == "svg" || reader.format() == "svgz")
        reader.setScaledSize(QSize(kSide, kSide));
    QImage image = reader.read();
    if (image.isNull()) {
        m_error = tr("This picture can't be opened. Choose a PNG, JPEG, WebP or SVG.");
        Q_EMIT changed();
        return false;
    }

    const int side = qMin(image.width(), image.height());
    image = image.copy((image.width() - side) / 2, (image.height() - side) / 2, side, side);
    if (side > kSide)
        image = image.scaled(kSide, kSide, Qt::IgnoreAspectRatio, Qt::SmoothTransformation);

    const QString dir = QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + QStringLiteral("/hypede");
    QDir().mkpath(dir);
    QString target = dir + QStringLiteral("/avatar.png");
    image.save(target, "PNG");
    if (QFileInfo(target).size() > kMaxBytes) {
        QFile::remove(target);
        target = dir + QStringLiteral("/avatar.jpg");
        image.convertToFormat(QImage::Format_RGB32).save(target, "JPEG", 90);
    }
    call(QStringLiteral("SetIconFile"), target, source);
    return true;
}

void Account::setRealName(const QString &name)
{
    const QString trimmed = name.trimmed();
    if (m_path.isEmpty() || trimmed == m_realName)
        return;
    call(QStringLiteral("SetRealName"), trimmed, {});
}

void Account::call(const QString &method, const QString &argument, const QString &choice)
{
    QDBusMessage message = QDBusMessage::createMethodCall(kAccounts, m_path, kUser, method);
    message << argument;
    message.setInteractiveAuthorizationAllowed(true);
    auto *watcher = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(message, 60000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher, choice]() {
        watcher->deleteLater();
        const QDBusPendingReply<> reply = *watcher;
        if (reply.isError()) {
            m_error = tr("Couldn't save: %1").arg(reply.error().message());
        } else {
            m_error.clear();
            if (!choice.isEmpty()) {
                m_choice = choice;
                QSettings settings = store();
                settings.setValue(QStringLiteral("account/picture"), choice);
            }
        }
        read();
    });
}
