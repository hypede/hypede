"""Типы файлов для значков «Файлов»."""

from __future__ import annotations

from .util import split_extension

# Категория →
CATEGORIES: dict[str, tuple[str, str, str]] = {
    "pdf": ("pdf", "#d93025", "#f28b82"),
    "document": ("document", "#1a73e8", "#8ab4f8"),
    "spreadsheet": ("spreadsheet", "#188038", "#81c995"),
    "presentation": ("presentation", "#e37400", "#fcc934"),
    "image": ("image", "#c5221f", "#f6aea9"),
    "drawing": ("drawing", "#d01884", "#ff8bcb"),
    "video": ("video", "#e8710a", "#fcad70"),
    "audio": ("audio", "#9334e6", "#d7aefb"),
    "archive": ("archive", "#795548", "#d7b49e"),
    "code": ("code", "#00796b", "#7fd8c9"),
    "web": ("web", "#0288d1", "#81d4fa"),
    "data": ("data", "#3949ab", "#a8b4f8"),
    "script": ("script", "#37474f", "#b0bec5"),
    "text": ("text", "#5f6368", "#c4c7c5"),
    "font": ("font", "#5e35b1", "#c5b3f6"),
    "disk": ("disk", "#455a64", "#b0bec5"),
    "package": ("package", "#b06000", "#fdc69c"),
    "android": ("android", "#1e8e3e", "#81c995"),
    "ebook": ("ebook", "#8d6e63", "#d7ccc8"),
    "key": ("key", "#b06000", "#fdd663"),
    "calendar": ("calendar", "#1967d2", "#8ab4f8"),
    "contact": ("contact", "#1967d2", "#8ab4f8"),
    "model": ("model", "#c2185b", "#f8bbd0"),
    "database": ("database", "#4527a0", "#b39ddb"),
    "email": ("email", "#1967d2", "#8ab4f8"),
    "subtitles": ("subtitles", "#5f6368", "#c4c7c5"),
    "unknown": ("unknown", "#5f6368", "#c4c7c5"),
}

_EXTENSIONS = {
    "pdf": "pdf",
    **dict.fromkeys(("doc", "docx", "odt", "ott", "rtf", "pages", "wpd", "abw"), "document"),
    **dict.fromkeys(("xls", "xlsx", "xlsm", "ods", "ots", "csv", "tsv", "numbers"), "spreadsheet"),
    **dict.fromkeys(("ppt", "pptx", "odp", "otp"), "presentation"),
    **dict.fromkeys(("png", "jpg", "jpeg", "gif", "webp", "bmp", "tif", "tiff", "heic", "heif",
                     "avif", "jxl", "ico", "raw", "cr2", "nef", "dng"), "image"),
    **dict.fromkeys(("svg", "svgz", "xcf", "psd", "kra", "ora", "ai", "eps", "odg", "drawio"), "drawing"),
    **dict.fromkeys(("mp4", "mkv", "webm", "avi", "mov", "wmv", "flv", "m4v", "mpg", "mpeg", "ogv",
                     "3gp"), "video"),
    **dict.fromkeys(("mp3", "flac", "ogg", "oga", "opus", "wav", "m4a", "aac", "wma", "aiff", "mid",
                     "midi"), "audio"),
    **dict.fromkeys(("zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz", "zst", "lz", "lzma", "cab",
                     "tar.gz", "tar.bz2", "tar.xz", "tar.zst"), "archive"),
    **dict.fromkeys(("py", "pyw", "js", "mjs", "cjs", "ts", "tsx", "jsx", "c", "h", "cc", "cpp", "cxx",
                     "hpp", "rs", "go", "java", "kt", "kts", "swift", "rb", "php", "pl", "lua", "cs",
                     "vala", "dart", "scala", "hs", "zig", "nim", "r", "jl", "css", "scss", "sass", "less",
                     "qml", "vue", "svelte", "sql", "asm", "s", "patch", "diff", "cmake", "mk"), "code"),
    **dict.fromkeys(("html", "htm", "xhtml", "mhtml", "url", "webloc"), "web"),
    **dict.fromkeys(("json", "jsonc", "json5", "xml", "yaml", "yml", "toml", "ini", "conf", "cfg",
                     "plist", "properties", "env", "desktop"), "data"),
    **dict.fromkeys(("sh", "bash", "zsh", "fish", "run", "bin", "appimage", "exe", "msi", "bat", "cmd",
                     "ps1", "out"), "script"),
    **dict.fromkeys(("txt", "md", "markdown", "rst", "log", "nfo", "tex", "org", "adoc"), "text"),
    **dict.fromkeys(("ttf", "otf", "woff", "woff2", "pfb", "fon"), "font"),
    **dict.fromkeys(("iso", "img", "dmg", "vhd", "vhdx", "vdi", "vmdk", "qcow2"), "disk"),
    **dict.fromkeys(("deb", "rpm", "flatpak", "flatpakref", "snap", "pkg", "whl", "jar", "msix"), "package"),
    **dict.fromkeys(("apk", "aab", "xapk"), "android"),
    **dict.fromkeys(("epub", "mobi", "azw", "azw3", "fb2", "djvu", "cbz", "cbr"), "ebook"),
    **dict.fromkeys(("pem", "crt", "cer", "der", "key", "pub", "gpg", "asc", "sig", "p12", "pfx",
                     "kdbx"), "key"),
    "ics": "calendar",
    **dict.fromkeys(("vcf", "vcard"), "contact"),
    **dict.fromkeys(("stl", "obj", "fbx", "blend", "gltf", "glb", "3mf", "step", "stp", "dae"), "model"),
    **dict.fromkeys(("db", "sqlite", "sqlite3", "mdb", "accdb", "odb"), "database"),
    **dict.fromkeys(("eml", "msg", "mbox"), "email"),
    **dict.fromkeys(("srt", "ass", "ssa", "vtt", "sub"), "subtitles"),
}

_ARCHIVE_TYPES = (
    "application/zip", "application/x-tar", "application/gzip", "application/x-gzip",
    "application/x-7z-compressed", "application/vnd.rar", "application/x-rar", "application/x-xz",
    "application/zstd", "application/x-bzip2", "application/x-compressed-tar", "application/x-bzip-compressed-tar",
    "application/x-xz-compressed-tar", "application/x-zstd-compressed-tar", "application/x-lzma",
)


def extension(name: str) -> str:
    """Расширение без точки, в нижнем регистре; .tar.gz — целиком."""
    _stem, ext = split_extension(name)
    return ext[1:].lower() if ext else ""


def classify(content_type: str | None, name: str) -> str:
    """Категория файла по расширению."""
    ext = extension(name)
    if ext in _EXTENSIONS:
        return _EXTENSIONS[ext]
    if "." in ext:
        tail = ext.rsplit(".", 1)[1]
        if tail in _EXTENSIONS:
            return _EXTENSIONS[tail]

    ct = (content_type or "").lower()
    if ct == "application/pdf":
        return "pdf"
    if ct.startswith("image/"):
        return "drawing" if "svg" in ct else "image"
    if ct.startswith("video/"):
        return "video"
    if ct.startswith("audio/"):
        return "audio"
    if ct in _ARCHIVE_TYPES:
        return "archive"
    if ct.startswith("font/") or ct.startswith("application/x-font"):
        return "font"
    if "spreadsheet" in ct or "excel" in ct:
        return "spreadsheet"
    if "presentation" in ct or "powerpoint" in ct:
        return "presentation"
    if "wordprocessing" in ct or "msword" in ct or ct.endswith("opendocument.text") or ct == "application/rtf":
        return "document"
    if ct in ("text/html", "application/xhtml+xml"):
        return "web"
    if ct in ("application/json", "application/xml", "text/xml", "application/x-yaml", "application/toml"):
        return "data"
    if ct in ("application/x-executable", "application/x-sharedlib", "application/x-shellscript",
              "application/x-pie-executable", "application/vnd.appimage", "application/x-ms-dos-executable",
              "application/x-msdownload"):
        return "script"
    if ct == "application/vnd.android.package-archive":
        return "android"
    if ct in ("application/epub+zip", "application/x-mobipocket-ebook", "image/vnd.djvu"):
        return "ebook"
    if ct == "text/calendar":
        return "calendar"
    if ct in ("text/vcard", "text/x-vcard"):
        return "contact"
    if ct in ("message/rfc822",):
        return "email"
    if ct in ("text/plain", "text/markdown", "text/x-log"):
        return "text"
    if ct.startswith("text/"):
        return "code"
    return "unknown"


def extension_label(name: str) -> str | None:
    """Подпись на плитке: расширение заглавными, если оно короткое."""
    ext = extension(name)
    if "." in ext:
        ext = ext.rsplit(".", 1)[1]
    if not ext or len(ext) > 4 or not ext.isalnum():
        return None
    return ext.upper()
