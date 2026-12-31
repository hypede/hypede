// Перевод строк для модулей на Rust

#pragma once

#include "rust/cxx.h"

#include <QCoreApplication>

inline QString translate(rust::Str context, rust::Str text)
{
    return QCoreApplication::translate(std::string(context).c_str(), std::string(text).c_str());
}
