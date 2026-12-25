// Renders every lesson body (npm run check:render), the Spectrum Lab panel and the quiz on the
// server to catch runtime errors in the first render (no browser here).
import { createServer } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

const root = new URL("..", import.meta.url).pathname;
const server = await createServer({ root, configFile: false, plugins: [svelte()], server: { middlewareMode: true }, appType: 'custom', logLevel: 'error' });
const { render } = await server.ssrLoadModule('svelte/server');
const { bodies } = await server.ssrLoadModule('/src/lib/lessons/index.js');
const { lessons } = await server.ssrLoadModule('/src/lib/course.js');
const { experiments } = await server.ssrLoadModule('/src/lib/experiments.js');
const Quiz = (await server.ssrLoadModule('/src/lib/Quiz.svelte')).default;
const Exp = (await server.ssrLoadModule('/src/lib/Experiment.svelte')).default;
let bad = 0;
for (const [id, Body] of Object.entries(bodies)) {
	try {
		const out = render(Body, { props: {} });
		const q = render(Quiz, { props: { lesson: lessons[id] } });
		console.log(id.padEnd(12), String(out.body.length).padStart(6), 'chars', q.body.length > 100 ? 'quiz ok' : 'QUIZ EMPTY');
	} catch (e) { bad++; console.log('FAIL', id, e.message); }
}
for (const e of experiments) {
	try { render(Exp, { props: { experiment: e, note: 'x' } }); } catch (err) { bad++; console.log('FAIL exp', e.id, err.message); }
}
await server.close();
process.exit(bad ? 1 : 0);
