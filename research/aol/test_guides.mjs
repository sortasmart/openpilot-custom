// Exercise the standalone page without network access or a browser dependency.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';

class Element {
  children = [];
  dataset = {};
  parentElement = {dataset:{}};
  selectedIndex = 0;
  setAttribute(name, value) { this[name] = value; }
  replaceChildren() { this.children = []; }
  append(child) { this.children.push(child); }
  add(child) { this.append(child); }
}

const page = readFileSync(process.argv[2], 'utf8');
const elements = new Map(Array.from(page.matchAll(/ id="([^"]+)"/g), m => [m[1], new Element()]));
const el = key => elements.get(key);
const document = {getElementById: el, createElement: () => new Element()};
runInNewContext(page.split('<script>')[1].split('</script>')[0], {document, Option: Element}, {timeout: 2000});
const status = key => el(key).textContent;
const click = key => el(key).onclick();
const choose = i => { el('scenario').selectedIndex = i; el('scenario').onchange(); };
assert.equal(status('goal'), 'Keep lane help');
assert.equal(status('lateral'), 'Suspended');
const lengths = [4,5,5,4,7,8,4,5];
assert.equal(el('scenario').children.length, lengths.length);
for (const [i, length] of lengths.entries()) {
  choose(i);
  for (let step=0; step<length; step++) {
    assert.ok(status('goal') && status('assumption'));
    assert.equal(el('next').disabled, step === length - 1);
    assert.equal(el('history').children.length, step+1);
    if ([1,2,6].includes(i) && [1,2].includes(step)) {
      assert.equal(status('goal'), 'Keep lane help');
      assert.equal(status('lateral'), 'Suspended');
      assert.equal(status('selection'), 'Selected');
    }
    if (i === 3 && [1,2].includes(step)) {
      assert.equal(status('goal'), 'Off');
      assert.equal(status('speed'), 'Unknown');
    }
    if (i === 7 && step === 2) assert.equal(status('goal'), 'Driver override');
    if (!el('next').disabled) click('next');
  }
  click('reset');
  assert.equal(el('back').disabled, true);
}
for(const button of el('switches').children){
  button.onclick();
  assert.equal(status('goal'), 'Custom sequence');
  click('back');
  assert.equal(status('goal'), 'Request lane help');
  assert.equal(el('next').disabled, false);
}
console.log('Passed 8 guided scenarios, 42 steps and 9 custom input round trips');
choose(6);
click('next');
assert.match(status('finding'), /22 qualifying accelerator/);
assert.equal(el('observed').hidden, false);
assert.equal(status('lateral'), 'Suspended');
el('switches').children[2].onclick();
assert.equal(el('observed').hidden, true);
click('back');
assert.equal(el('observed').hidden, false);
choose(1);
assert.match(status('finding'), /49 qualifying brake/);
choose(2);
assert.match(status('finding'), /196 qualifying accelerator/);
choose(3);
assert.equal(el('observed').hidden, true);
