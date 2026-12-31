#include "app.h"
#include "mainwindow.h"

#include <QDir>
#include <QFontDatabase>
#include <QIcon>
#include <QLibraryInfo>
#include <QLocale>
#include <QPointer>
#include <QQuickStyle>
#include <QStyleFactory>
#include <QTimer>

namespace
{

QPointer<MainWindow> mainWindow;

QString text(rust::Str value)
{
    return QString::fromUtf8(value.data(), qsizetype(value.size()));
}

std::vector<char *> pointers(std::vector<std::string> &args)
{
    std::vector<char *> argv;
    for (std::string &arg : args)
        argv.push_back(arg.data());
    argv.push_back(nullptr);
    return argv;
}

template<typename F>
void withWindow(F action)
{
    QMetaObject::invokeMethod(qApp, [action] {
        if (mainWindow)
            action(mainWindow.data());
    }, Qt::QueuedConnection);
}

}

App::App(rust::Slice<const rust::String> args, rust::Str version, rust::Str iconTheme)
    : m_args(args.begin(), args.end())
    , m_argv(pointers(m_args))
    , m_argc(int(m_args.size()))
    , m_app(m_argc, m_argv.data())
{
    m_app.setApplicationName(QStringLiteral("hypede-settings"));
    m_app.setOrganizationDomain(QStringLiteral("hypede.dev"));
    m_app.setApplicationVersion(text(version));
    if (m_translator.load(QLocale(), QStringLiteral("hypede-settings"), QStringLiteral("_"), QStringLiteral(":/i18n")))
        m_app.installTranslator(&m_translator);
    m_app.setApplicationDisplayName(QCoreApplication::translate("MainWindow", "Settings"));

    const bool breeze = QStyleFactory::keys().contains(QStringLiteral("Breeze"), Qt::CaseInsensitive);
    QApplication::setStyle(breeze ? QStringLiteral("Breeze") : QStringLiteral("Fusion"));
    if (qEnvironmentVariableIsEmpty("QT_QUICK_CONTROLS_STYLE")) {
        const bool kde = QDir(QLibraryInfo::path(QLibraryInfo::QmlImportsPath) + QStringLiteral("/org/kde/desktop")).exists();
        QQuickStyle::setStyle(kde ? QStringLiteral("org.kde.desktop") : QStringLiteral("Fusion"));
    }
    if (!iconTheme.empty())
        QIcon::setThemeName(text(iconTheme));
    QIcon::setFallbackThemeName(QStringLiteral("breeze"));

    for (const QString &family : {QStringLiteral("Google Sans Text"), QStringLiteral("Google Sans"), QStringLiteral("Roboto")}) {
        if (QFontDatabase::hasFamily(family)) {
            QFont font(family);
            font.setPointSizeF(10.5);
            QGuiApplication::setFont(font);
            break;
        }
    }
}

App::~App() = default;

void App::open(rust::Str page, rust::Str kcm, rust::Str search)
{
    m_window = std::make_unique<MainWindow>(text(page), text(kcm), text(search));
    mainWindow = m_window.get();
    m_window->show();

    const QString grabPath = qEnvironmentVariable("HYPEDE_SETTINGS_GRAB");
    if (!grabPath.isEmpty()) {
        QTimer::singleShot(qEnvironmentVariableIntValue("HYPEDE_SETTINGS_GRAB_DELAY") ?: 3000, m_window.get(),
                           [window = m_window.get(), grabPath] { window->grab().save(grabPath); });
    }
}

std::unique_ptr<App> startApp(rust::Slice<const rust::String> args, rust::Str version, rust::Str iconTheme)
{
    QApplication::setDesktopFileName(QStringLiteral("dev.hypede.Settings"));
    return std::make_unique<App>(args, version, iconTheme);
}

void setDark(bool dark)
{
    applyKdeColorScheme(dark);
}

void activatePage(rust::Str page, rust::Str kcm)
{
    withWindow([page = text(page), kcm = text(kcm)](MainWindow *window) { window->activatePage(page, kcm); });
}

void activateSearch(rust::Str search)
{
    withWindow([search = text(search)](MainWindow *window) { window->activateSearch(search); });
}
