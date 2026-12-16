// Учётная запись

#pragma once

#include <QObject>
#include <QQmlEngine>
#include <QStringList>
#include <QUrl>

class Account : public QObject
{
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

    Q_PROPERTY(bool available READ available NOTIFY changed)
    Q_PROPERTY(QString login READ login CONSTANT)
    Q_PROPERTY(QString realName READ realName NOTIFY changed)
    // Адрес текущего фото для Image или пустая строка
    Q_PROPERTY(QString picture READ picture NOTIFY changed)
    // Из какой картинки сделано фото
    Q_PROPERTY(QString choice READ choice NOTIFY changed)
    Q_PROPERTY(QString error READ error NOTIFY changed)

public:
    explicit Account(QObject *parent = nullptr);
    static Account *create(QQmlEngine *, QJSEngine *);

    bool available() const { return !m_path.isEmpty(); }
    QString login() const;
    QString realName() const { return m_realName; }
    QString picture() const { return m_picture; }
    QString choice() const { return m_choice; }
    QString error() const { return m_error; }

    // Готовые картинки HypeDE
    Q_INVOKABLE QStringList builtins() const;
    Q_INVOKABLE bool setPicture(const QUrl &file);
    Q_INVOKABLE void setRealName(const QString &name);

Q_SIGNALS:
    void changed();

private Q_SLOTS:
    void read();

private:
    void call(const QString &method, const QString &argument, const QString &choice);

    QString m_path;
    QString m_realName;
    QString m_picture;
    QString m_choice;
    QString m_error;
    int m_revision = 0;
};
