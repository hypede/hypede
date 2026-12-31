// Прослойка запуска Qt: приложение и окно. Остальной запуск — в app.rs

#pragma once

#include "rust/cxx.h"

#include <QApplication>
#include <QTranslator>

#include <memory>
#include <vector>

class MainWindow;

class App
{
public:
    App(rust::Slice<const rust::String> args, rust::Str version, rust::Str iconTheme);
    ~App();

    void open(rust::Str page, rust::Str kcm, rust::Str search);
    int exec() const { return QApplication::exec(); }

private:
    // QApplication хранит ссылки на argc и argv
    std::vector<std::string> m_args;
    std::vector<char *> m_argv;
    int m_argc;
    QApplication m_app;
    QTranslator m_translator;
    std::unique_ptr<MainWindow> m_window;
};

std::unique_ptr<App> startApp(rust::Slice<const rust::String> args, rust::Str version, rust::Str iconTheme);

// Палитра KDE для модулей
void setDark(bool dark);

// Запросы второго экземпляра: можно звать из любого потока
void activatePage(rust::Str page, rust::Str kcm);
void activateSearch(rust::Str text);
