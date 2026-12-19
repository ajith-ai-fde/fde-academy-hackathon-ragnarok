// Use the same files as the web app and gallery. Keep only these assets in the bundle.
import { copyFileSync, mkdirSync } from 'node:fs';
mkdirSync('public', { recursive: true });
function asset(src, name) {
  copyFileSync('../' + src, 'public/' + name);
}
for (const name of ['lanesure.svg', 'road-shield.svg']) {
  asset('web/src/assets/brand/' + name, name);
}
for (const device of ['desktop', 'mobile']) {
  for (const page of ['home', 'chat', 'answer']) {
    asset('screenshots/' + device + '/' + page + '.png', device + '-' + page + '.png');
  }
}
asset('screenshots/archive/02-estimate-evidence.png', 'estimate.png');
for (const name of [
  'figtree-latin-500-normal.woff2',
  'figtree-latin-700-normal.woff2',
  'figtree.LICENSE.txt',
]) {
  asset('web/node_modules/@astryxdesign/theme-neutral/fonts/' + name, name);
}
