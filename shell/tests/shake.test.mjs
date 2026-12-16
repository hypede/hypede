// Тесты распознавания встряхивания
import assert from 'node:assert/strict';
import {ShakeDetector} from '../extension/hypede-shell@hypede.dev/shake.js';

// Пропускает траекторию через детектор
function detect(points, scale = 1) {
    const detector = new ShakeDetector();
    return points.some(([x, y, t]) => detector.feed(x, y, t, scale, 1835));
}

// Синусоида вдоль оси
function wave({amplitude, hz, seconds = 1.5, step = 8, axis = 'x', cx = 800, cy = 450}) {
    const points = [];
    for (let t = 0; t <= seconds * 1000; t += step) {
        const d = amplitude * Math.sin(2 * Math.PI * hz * t / 1000);
        points.push(axis === 'x' ? [cx + d, cy, t] : [cx, cy + d, t]);
    }
    return points;
}

// Перемещение по прямой за duration мс, потом пауза
function moves(stops, duration, pause, step = 8) {
    const points = [];
    let t = 0;
    for (let i = 1; i < stops.length; i++) {
        const [x0, y0] = stops[i - 1], [x1, y1] = stops[i];
        for (let s = 0; s <= duration; s += step) {
            const k = s / duration;
            const e = k * k * (3 - 2 * k);
            points.push([x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, t + s]);
        }
        t += duration + pause;
    }
    return points;
}

let checks = 0;
function check(name, value, expected) {
    assert.equal(value, expected, name);
    checks++;
}

check('быстрое широкое встряхивание', detect(wave({amplitude: 150, hz: 4})), true);
check('встряхивание поменьше', detect(wave({amplitude: 90, hz: 3.5})), true);
check('вертикальное встряхивание', detect(wave({amplitude: 120, hz: 4, axis: 'y'})), true);
check('редкие события мыши (60 Гц)', detect(wave({amplitude: 150, hz: 4, step: 16})), true);
check('экран 2x: размах в физических пикселях вдвое больше',
    detect(wave({amplitude: 240, hz: 4}), 2), true);

check('медленное покачивание', detect(wave({amplitude: 200, hz: 1, seconds: 3})), false);
check('мелкое дрожание руки', detect(wave({amplitude: 5, hz: 8})), false);
check('мелкое быстрое покачивание', detect(wave({amplitude: 30, hz: 5})), false);
check('перемещения между двумя кнопками',
    detect(moves([[400, 400], [700, 400], [400, 400], [700, 400], [400, 400], [700, 400]], 200, 150)), false);
check('то же без пауз', detect(moves([[400, 400], [700, 400], [400, 400], [700, 400], [400, 400]], 400, 0)), false);
check('бросок через экран и обратно', detect(moves([[100, 500], [1500, 500], [100, 500]], 250, 0)), false);
check('зигзаг по тексту сверху вниз',
    detect(moves([[200, 100], [900, 130], [200, 160], [900, 190], [200, 220]], 450, 80)), false);
check('встряхивание с паузами посередине',
    detect([...wave({amplitude: 150, hz: 4, seconds: 0.35}),
        ...wave({amplitude: 150, hz: 4, seconds: 0.35}).map(([x, y, t]) => [x, y, t + 700])]), false);

{
    const points = [];
    for (let t = 0, i = 0; t < 2000; t += 8, i++) {
        if (i % 2)
            points.push([800, 450, t]);
        else
            points.push([800 + (i % 4 ? 900 : -700), 450 + (i % 3 - 1) * 300, t]);
    }
    check('игра телепортирует указатель', detect(points), false);
}

{
    const detector = new ShakeDetector();
    detector.feed(10, 10, 0);
    detector.feed(1500, 800, 8);
    const shake = wave({amplitude: 150, hz: 4, seconds: 1}).map(([x, y, t]) => [x, y, t + 20]);
    check('сразу после телепорта', shake.some(([x, y, t]) => detector.feed(x, y, t, 1, 1835)), false);
    const later = wave({amplitude: 150, hz: 4, seconds: 1.5}).map(([x, y, t]) => [x, y, t + 3000]);
    check('через несколько секунд', later.some(([x, y, t]) => detector.feed(x, y, t, 1, 1835)), true);
}

console.log(`встряхивание: ${checks} проверок пройдено`);
