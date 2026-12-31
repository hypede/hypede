"""Провайдеры ИИ-помощника."""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import quote

# Чат локального ИИ лежит рядом с программой
LOCAL_CHAT = "file://" + os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                      "local", "chat.html")


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    chat_url: str
    login_url: str
    # Сайты самого провайдера
    domains: tuple[str, ...]
    # Адрес чата с уже вписанным вопросом
    prompt_url: str | None = None
    # Своя страница чата: модель на этом компьютере или облако HypeDE
    local: bool = False
    cloud: bool = False

    def url_for_prompt(self, prompt: str) -> str | None:
        if not self.prompt_url or not prompt:
            return None
        return self.prompt_url.replace("%s", quote(prompt))

    def owns(self, host: str) -> bool:
        return any(host == d or host.endswith("." + d) for d in self.domains)


# Вход через Google, Apple и Microsoft
_SSO = ("accounts.google.com", "google.com", "gstatic.com", "googleusercontent.com",
        "appleid.apple.com", "apple.com", "login.microsoftonline.com", "live.com",
        "microsoft.com")

PROVIDERS: dict[str, Provider] = {p.id: p for p in (
    Provider("claude", "Claude", "https://claude.ai/new", "https://claude.ai/login",
             ("claude.ai", "anthropic.com") + _SSO, "https://claude.ai/new?q=%s"),
    Provider("gemini", "Gemini", "https://gemini.google.com/app",
             "https://accounts.google.com/ServiceLogin?continue=https://gemini.google.com/app",
             ("gemini.google.com",) + _SSO),
    Provider("mistral", "Mistral", "https://chat.mistral.ai/chat", "https://chat.mistral.ai/login",
             ("mistral.ai",) + _SSO, "https://chat.mistral.ai/chat?q=%s"),
    Provider("chatgpt", "ChatGPT", "https://chatgpt.com/", "https://chatgpt.com/auth/login",
             ("chatgpt.com", "openai.com", "oaistatic.com", "oaiusercontent.com") + _SSO,
             "https://chatgpt.com/?q=%s"),
    Provider("grok", "Grok", "https://grok.com/", "https://accounts.x.ai/sign-in",
             ("grok.com", "x.ai", "x.com", "twitter.com") + _SSO, "https://grok.com/?q=%s"),
    Provider("deepseek", "DeepSeek", "https://chat.deepseek.com/", "https://chat.deepseek.com/sign_in",
             ("deepseek.com",) + _SSO),
    Provider("cloud", "HypeDE Cloud", LOCAL_CHAT + "?cloud=1", LOCAL_CHAT + "?cloud=1", (), local=True, cloud=True),
    Provider("local", "HypeDE AI", LOCAL_CHAT, LOCAL_CHAT, (), local=True),
)}

DEFAULT = "claude"


def get(provider_id: str) -> Provider:
    return PROVIDERS.get(provider_id) or PROVIDERS[DEFAULT]
