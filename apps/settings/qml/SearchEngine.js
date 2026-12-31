.pragma library

// Поиск по «Настройкам»: опечатки, неверная раскладка, ранжирование

const EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,.`"
const RU = "йцукенгшщзхъфывапролджэячсмитьбюё"
const UK = "йцукенгшщзхїфівапролджєячсмитьбю'"

function convert(text, from, to) {
    let out = ""
    for (const ch of text) {
        const i = from.indexOf(ch)
        out += i >= 0 ? to[i] : ch
    }
    return out
}

function normalize(text) {
    return String(text || "").toLocaleLowerCase().replace(/ё/g, "е")
        .normalize("NFKD").replace(/[̀-ͯ]/g, "")
        .replace(/[­‐-―−-]/g, "")
        .replace(/[\s.,;:!?'"«»„“”()[\]{}\/\\|+*=<>#&@%^~`_]+/g, " ")
        .trim()
}

function words(text) {
    const n = normalize(text)
    return n ? n.split(" ") : []
}

// Расстояние Дамерау — Левенштейна, не больше max + 1
function distance(a, b, max) {
    if (Math.abs(a.length - b.length) > max)
        return max + 1
    let before = []
    let prev = []
    for (let j = 0; j <= b.length; j++)
        prev[j] = j
    for (let i = 1; i <= a.length; i++) {
        const cur = [i]
        let best = i
        for (let j = 1; j <= b.length; j++) {
            let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1))
            if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1])
                v = Math.min(v, before[j - 2] + 1)
            cur[j] = v
            best = Math.min(best, v)
        }
        if (best > max)
            return max + 1
        before = prev
        prev = cur
    }
    return prev[b.length]
}

function allowed(word) {
    return word.length >= 7 ? 2 : word.length >= 4 ? 1 : 0
}

// Похожее слово из списка: «блютус» → «блютуз», «нстройки» → «настройки»
function closest(word, tokens) {
    const max = allowed(word)
    let best = ""
    let bestDistance = max + 1
    for (const token of tokens) {
        let d = distance(word, token, max)
        if (d > 1 && word.length >= 5 && token.length > word.length && distance(word, token.slice(0, word.length), 1) <= 1)
            d = 1
        if (d < bestDistance) {
            best = token
            bestDistance = d
        }
    }
    return bestDistance <= max ? best : ""
}

function entry(kind, fields, own, context) {
    const ownText = normalize(own)
    return Object.assign({ kind: kind, titleN: normalize(fields.title), own: ownText,
                           context: normalize(context), tokens: ownText.split(" ") }, fields)
}

// Плоский список страниц, строк и подсказок
function buildIndex(pages, tips) {
    const entries = []
    pages.forEach(p => {
        const pageText = p.title + " " + (p.keywords || "")
        entries.push(entry("page", { page: p.id, kcm: p.kcm || "", title: p.title, subtitle: p.subtitle || "",
                                     icon: p.icon, section: -1, row: -1 },
                           pageText + " " + (p.subtitle || ""), ""))
        ;(p.sections || []).forEach((s, si) => {
            s.rows.forEach((r, ri) => {
                if (r.type === "note")
                    return
                entries.push(entry("row", { page: p.id, kcm: r.type === "kcm" ? r.kcm : "", title: r.title,
                                            subtitle: p.title + (s.title && s.title !== r.title ? " › " + s.title : ""),
                                            icon: r.icon || p.icon, section: si, row: ri },
                                   [r.title, r.subtitle, r.keywords, s.title].join(" "), pageText))
            })
        })
    })
    tips.forEach(t => entries.push(entry("tip", { tip: t, page: "", kcm: "", title: t.title, subtitle: t.text,
                                                  icon: t.icon, section: -1, row: -1 },
                                         [t.title, t.text, t.keywords].join(" "), "")))
    entries.forEach((e, i) => e.order = i)
    return entries
}

function wordScore(e, w) {
    const short = w.length < 3
    if (e.titleN.startsWith(w))
        return 100
    if ((" " + e.titleN).includes(" " + w))
        return 70
    if (!short && e.titleN.includes(w))
        return 45
    if ((" " + e.own).includes(" " + w))
        return 30
    if (!short && e.own.includes(w))
        return 20
    if ((" " + e.context).includes(" " + w) || (!short && e.context.includes(w)))
        return 4
    return 0
}

function run(index, query, fuzzy) {
    const found = []
    for (const e of index) {
        let score = { page: 12, tip: 20, row: 0 }[e.kind]
        let own = false
        const fixes = {}
        for (const w of query) {
            let s = wordScore(e, w)
            if (!s && fuzzy) {
                const token = closest(w, e.tokens)
                if (token) {
                    fixes[w] = token
                    s = 12
                }
            }
            if (!s) {
                score = -1
                break
            }
            own = own || s > 4
            score += s
        }
        if (score >= 0 && own)
            found.push({ e: e, score: score, fixes: fixes })
    }
    found.sort((a, b) => b.score - a.score || a.e.order - b.e.order)
    return found
}

function pack(found, shown, note) {
    return { results: found.map(f => f.e), shown: shown, note: note }
}

// { results, shown — что на самом деле искали, note: "" | "layout" | "typo" }
function search(index, text) {
    const query = words(text)
    if (query.length === 0)
        return pack([], "", "")
    const exact = run(index, query, false)
    if (exact.length > 0)
        return pack(exact, text, "")

    const raw = text.toLocaleLowerCase()
    const variants = /[a-z[\];',.`]/.test(raw) ? [convert(raw, EN, RU), convert(raw, EN, UK)] : []
    if (/[а-яёіїєґ]/.test(raw))
        variants.push(convert(raw, RU, EN), convert(raw, UK, EN))
    let best = null
    for (const v of variants) {
        const found = run(index, words(v), false)
        if (found.length > 0 && (!best || found[0].score > best.found[0].score))
            best = { found: found, text: v }
    }
    if (best)
        return pack(best.found, best.text.trim(), "layout")

    const fuzzy = run(index, query, true)
    if (fuzzy.length > 0)
        return pack(fuzzy, query.map(w => fuzzy[0].fixes[w] || w).join(" "), "typo")
    return pack([], text, "")
}

function escape(ch) {
    return ch === "&" ? "&amp;" : ch === "<" ? "&lt;" : ch === ">" ? "&gt;" : ch
}

// Название с найденными словами жирным
function highlight(title, text) {
    const lower = String(title).toLocaleLowerCase().replace(/ё/g, "е")
    const marks = []
    for (const w of words(text)) {
        const at = w.length > 1 ? lower.indexOf(w) : -1
        for (let k = at; at >= 0 && k < at + w.length; k++)
            marks[k] = true
    }
    let out = ""
    let open = false
    for (let i = 0; i < title.length; i++) {
        if (!!marks[i] !== open) {
            open = !open
            out += open ? "<b>" : "</b>"
        }
        out += escape(title[i])
    }
    return open ? out + "</b>" : out
}
