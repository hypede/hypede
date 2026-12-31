// То из Qt и KDE, к чему нет привязок в cxx-qt-lib. Зовёт qt.rs

#pragma once

#include "rust/cxx.h"

#include <kcoreaddons_version.h>

#include <QDateTime>
#include <QDesktopServices>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QFontDatabase>
#include <QImage>
#include <QImageReader>
#include <QLocale>
#include <QSettings>
#include <QStringList>
#include <QUrl>

namespace qt
{

inline QString kfVersion()
{
    return QStringLiteral(KCOREADDONS_VERSION_STRING);
}

inline QString qtVersion()
{
    return QString::fromLatin1(qVersion());
}

inline bool openUrl(const QUrl &url)
{
    return QDesktopServices::openUrl(url);
}

inline QStringList fontFamilies()
{
    QStringList families = QFontDatabase::families();
    families.removeDuplicates();
    families.removeIf([](const QString &family) { return family.startsWith(QLatin1Char('.')); });
    return families;
}

// Язык

inline QString currentLocale()
{
    return QLocale().name();
}

inline QString localeName(const QString &code)
{
    const QLocale locale(code);
    QString language = locale.nativeLanguageName();
    if (!language.isEmpty())
        language[0] = language[0].toUpper();
    const QString territory = locale.nativeTerritoryName();
    return territory.isEmpty() ? language : QStringLiteral("%1 (%2)").arg(language, territory);
}

inline QString formatSample(const QString &code)
{
    const QLocale locale(code);
    const QDateTime now = QDateTime::currentDateTime();
    return QStringLiteral("%1 · %2 · %3").arg(locale.toString(now.date(), QLocale::ShortFormat),
                                             locale.toString(now.time(), QLocale::ShortFormat),
                                             locale.toString(1234567.89, 'f', 2));
}

inline QString formatSize(std::int64_t bytes)
{
    return QLocale().formattedDataSize(bytes, 1, QLocale::DataSizeTraditionalFormat);
}

// Картинки

inline bool canReadImageFormat(rust::Str extension)
{
    return QImageReader::supportedImageFormats().contains(QByteArray(extension.data(), qsizetype(extension.size())));
}

inline bool canReadImage(const QString &path)
{
    return QImageReader(path).canRead();
}

// Квадратное фото для AccountsService; пустая строка — картинка не открылась
inline QString saveAvatar(const QString &source, const QString &dir)
{
    constexpr int maxSide = 512;
    // Предел AccountsService — 1 МБ
    constexpr qint64 maxBytes = 900 * 1024;

    QImageReader reader(source);
    reader.setAutoTransform(true);
    if (reader.format() == "svg" || reader.format() == "svgz")
        reader.setScaledSize(QSize(maxSide, maxSide));
    QImage image = reader.read();
    if (image.isNull())
        return {};

    const int side = qMin(image.width(), image.height());
    image = image.copy((image.width() - side) / 2, (image.height() - side) / 2, side, side);
    if (side > maxSide)
        image = image.scaled(maxSide, maxSide, Qt::IgnoreAspectRatio, Qt::SmoothTransformation);

    QDir().mkpath(dir);
    QString target = dir + QStringLiteral("/avatar.png");
    image.save(target, "PNG");
    if (QFileInfo(target).size() > maxBytes) {
        QFile::remove(target);
        target = dir + QStringLiteral("/avatar.jpg");
        image.convertToFormat(QImage::Format_RGB32).save(target, "JPEG", 90);
    }
    return target;
}

// Свои настройки программы: ~/.config/hypede/settings.conf

inline QString setting(const QString &key)
{
    return QSettings(QStringLiteral("hypede"), QStringLiteral("settings")).value(key).toString();
}

inline void setSetting(const QString &key, const QString &value)
{
    QSettings(QStringLiteral("hypede"), QStringLiteral("settings")).setValue(key, value);
}

}
