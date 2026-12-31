// Тесты поиска «Настроек»: опечатки, неверная раскладка, подсветка
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const source = readFileSync(new URL('../qml/SearchEngine.js', import.meta.url), 'utf8').replace('.pragma library', '');
const Engine = new Function(`${source}; return {buildIndex, search, highlight};`)();

const pages = [
    {id: 'bluetooth', title: 'Bluetooth', keywords: 'bluetooth блютуз', sections: [
        {title: '', rows: [{type: 'toggle', title: 'Bluetooth', keywords: 'bluetooth'}]}]},
    {id: 'device', title: 'Устройство', sections: [
        {title: 'Звук', rows: [{type: 'slider', title: 'Громкость', keywords: 'звук громкость volume'}]}]},
    {id: 'personalization', title: 'Персонализация', keywords: 'обои wallpaper', sections: []},
];
const tips = [{title: 'Снимок экрана', text: 'Нажмите PrtSc', keywords: 'скриншот screenshot'}];
const index = Engine.buildIndex(pages, tips);
const search = text => Engine.search(index, text);

let found = search('блютус');
assert.equal(found.note, 'typo');
assert.equal(found.shown, 'блютуз');
assert.equal(found.results[0].page, 'bluetooth');

found = search('pder');
assert.equal(found.note, 'layout');
assert.equal(found.shown, 'звук');
assert.equal(found.results[0].title, 'Громкость');

found = search('обои');
assert.equal(found.note, '');
assert.equal(found.results[0].page, 'personalization');

assert.equal(search('скриншот').results[0].kind, 'tip');
assert.equal(search('qqqqqq').results.length, 0);
assert.equal(search('кнопочка').results.length, 0);
assert.equal(search('персонализаци').results[0].page, 'personalization');
assert.equal(search('пресонал').note, 'typo');
assert.equal(Engine.highlight('Звук', 'зв'), '<b>Зв</b>ук');
assert.equal(Engine.highlight('A & B', 'b'), 'A &amp; B');

console.log('поиск в «Настройках»: проверки пройдены');
