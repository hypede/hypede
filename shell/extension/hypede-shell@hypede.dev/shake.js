// Распознавание встряхивания мыши

export const DEFAULTS = {
    window: 1000,
    minTurns: 4,
    minStroke: 50,
    maxStrokeTime: 320,
    minRatio: 3.2,
    minSpan: 110,
    minSpeed: 900,
    jitter: 10,
    maxGap: 220,
    warp: 0.3,
    cooldown: 2500,
};

class Axis {
    constructor() {
        this.reset();
    }

    reset() {
        this.dir = 0;
        this.start = null;
        this.startTime = 0;
        this.extreme = null;
        this.extremeTime = 0;
        this.turns = [];
    }

    // Возвращает время разворота
    feed(value, t, o, scale) {
        if (this.start === null) {
            this.start = this.extreme = value;
            this.startTime = this.extremeTime = t;
            return null;
        }
        const delta = value - this.extreme;
        if (this.dir === 0) {
            if (Math.abs(delta) >= o.jitter * scale) {
                this.dir = Math.sign(delta);
                this.extreme = value;
                this.extremeTime = t;
            }
            return null;
        }
        if (Math.sign(delta) === this.dir || delta === 0) {
            this.extreme = value;
            this.extremeTime = t;
            return null;
        }
        if (Math.abs(delta) < o.jitter * scale)
            return null;

        const stroke = Math.abs(this.extreme - this.start);
        const time = this.extremeTime - this.startTime;
        const turn = this.extremeTime;
        const counted = stroke >= o.minStroke * scale && time <= o.maxStrokeTime;
        this.start = this.extreme;
        this.startTime = this.extremeTime;
        this.dir = -this.dir;
        this.extreme = value;
        this.extremeTime = t;
        if (!counted) {
            this.turns = [];
            return null;
        }
        this.turns.push(turn);
        return turn;
    }

    prune(now, window) {
        while (this.turns.length && now - this.turns[0] > window)
            this.turns.shift();
    }
}

export class ShakeDetector {
    constructor(options = {}) {
        this.options = {...DEFAULTS, ...options};
        this._x = new Axis();
        this._y = new Axis();
        this._points = [];
        this._blockedUntil = 0;
        this.speed = 0;
    }

    reset() {
        this._x.reset();
        this._y.reset();
        this._points = [];
        this.speed = 0;
    }

    block(t, duration = this.options.cooldown) {
        this._blockedUntil = Math.max(this._blockedUntil, t + duration);
        this.reset();
    }

    feed(x, y, t, scale = 1, diagonal = 2200) {
        const o = this.options;
        const points = this._points;
        const last = points[points.length - 1];

        if (last) {
            const dt = t - last.t;
            if (dt <= 0)
                return false;
            const jump = Math.hypot(x - last.x, y - last.y);
            this.speed = jump / dt * 1000;
            if (jump > diagonal * o.warp && dt < 60) {
                this.block(t);
                return false;
            }
            if (dt > o.maxGap)
                this.reset();
        }
        if (t < this._blockedUntil)
            return false;

        points.push({x, y, t});
        while (points.length && t - points[0].t > o.window)
            points.shift();

        this._x.feed(x, t, o, scale);
        this._y.feed(y, t, o, scale);
        this._x.prune(t, o.window);
        this._y.prune(t, o.window);
        if (Math.max(this._x.turns.length, this._y.turns.length) < o.minTurns)
            return false;

        let path = 0;
        let minX = points[0].x, maxX = minX, minY = points[0].y, maxY = minY;
        for (let i = 1; i < points.length; i++) {
            const p = points[i], q = points[i - 1];
            path += Math.hypot(p.x - q.x, p.y - q.y);
            minX = Math.min(minX, p.x);
            maxX = Math.max(maxX, p.x);
            minY = Math.min(minY, p.y);
            maxY = Math.max(maxY, p.y);
        }
        const span = Math.hypot(maxX - minX, maxY - minY);
        const duration = points[points.length - 1].t - points[0].t;
        if (span < o.minSpan * scale || duration <= 0)
            return false;
        if (path / span < o.minRatio)
            return false;
        if (path / duration * 1000 < o.minSpeed * scale)
            return false;

        this.reset();
        return true;
    }
}
