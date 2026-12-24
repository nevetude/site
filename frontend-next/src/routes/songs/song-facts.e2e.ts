import { expect, test, type Page } from '@playwright/test';
import type { SongDetail } from '#lib/api/client.js';

// The facts of a song say only what is known: no row for an empty place or an unseen count, no row for the content
// (the explicit mark stands by the title). A stub stands in the place of the text as the same word as in the type of
// a stub album; a song with no text shows no skeleton of one and no note about it.

const when = '2026-01-01T00:00:00Z';

const song = (over: Partial<SongDetail>): SongDetail => ({
	id: 5,
	genius_id: 50,
	name: 'Tune',
	base_name: 'Tune',
	variant: null,
	disambiguator: null,
	import_state: 'full',
	language: null,
	release_date: '2020-05-17',
	release_date_precision: 'day',
	description: null,
	description_dom: null,
	description_refs: [],
	recording_location: null,
	explicit: false,
	instrumental: false,
	lyrics_state: null,
	genius_url: null,
	cover_url: null,
	cover_thumbnail_url: null,
	cover_primary_color: null,
	cover_secondary_color: null,
	view_count: null,
	genre: null,
	tags: [],
	artists: [
		{
			id: 1,
			genius_id: 11,
			base_name: 'Ann',
			cover_url: null,
			genius_url: null,
			artist_type: 'person',
			import_state: 'full'
		}
	],
	featured: [],
	credits: [],
	albums: [],
	related: [],
	videos: [],
	audios: [],
	created_at: when,
	updated_at: when,
	imports: [],
	history: [],
	edited: [],
	...over
});

async function serve(page: Page, detail: SongDetail) {
	await page.route('**/api/v1/**', (route) => {
		const path = new URL(route.request().url()).pathname.replace('/api/v1', '');
		if (path === '/me')
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		if (path.endsWith('/lyrics')) return route.fulfill({ json: null });
		return route.fulfill({ json: detail });
	});
}

const facts = (page: Page) => page.getByRole('region', { name: 'Facts about the song' });

test('a fact with nothing to say has no row, and the content has no row at all', async ({
	page
}) => {
	await serve(page, song({ recording_location: 'Black Lodge Studio', explicit: true }));
	await page.goto('/songs/5');
	const panel = facts(page);
	await expect(panel.getByText('Recorded')).toBeVisible();
	await expect(panel.getByText('Black Lodge Studio')).toBeVisible();
	await expect(panel.getByText('Views', { exact: true })).toHaveCount(0);
	await expect(panel.getByText('Content', { exact: true })).toHaveCount(0);
	await expect(panel.getByText('Explicit', { exact: true })).toHaveCount(0);
});

test('the views stand when they are known, and an empty place stays silent', async ({ page }) => {
	await serve(page, song({ view_count: 1234 }));
	await page.goto('/songs/5');
	const panel = facts(page);
	await expect(panel.getByText('Views', { exact: true })).toBeVisible();
	await expect(panel.getByText('1.2K')).toBeVisible();
	await expect(panel.getByText('Recorded', { exact: true })).toHaveCount(0);
});

test('a stub stands in the place of the text, the same word as in the type of an album', async ({
	page
}) => {
	await serve(
		page,
		song({ import_state: 'stub', genius_url: 'https://genius.com/ann-tune-lyrics' })
	);
	await page.goto('/songs/5');
	const word = page.getByText('Stub', { exact: true });
	await expect(word).toBeVisible();
	await expect(word).toHaveClass(/text-warning/);
	// In the place of the text, under the title; and said once: no badge beside the title, no row in the facts.
	const under = await page.evaluate(() => {
		const h1 = document.querySelector('h1')!.getBoundingClientRect();
		const w = [...document.querySelectorAll('p')].find((p) => p.textContent === 'Stub')!;
		return w.getBoundingClientRect().top > h1.bottom;
	});
	expect(under).toBe(true);
	await expect(page.getByText('Stub: not imported in full')).toHaveCount(0);
	await expect(facts(page).getByText('Stub', { exact: true })).toHaveCount(0);
	await expect(page.locator('section.notched-right div[class*="h-2.5"]')).toHaveCount(0);
	await expect(page.getByText('Lyrics are not available yet')).toHaveCount(0);
});

test('a song with no text shows no skeleton and no note about it', async ({ page }) => {
	await serve(page, song({}));
	await page.goto('/songs/5');
	await expect(page.locator('h1')).toBeVisible();
	await expect(page.locator('section.notched-right div[class*="h-2.5"]')).toHaveCount(0);
	await expect(page.getByText('Lyrics are not available yet')).toHaveCount(0);
	await expect(page.getByText('Stub', { exact: true })).toHaveCount(0);
});

test('an instrumental says so in the place of the text', async ({ page }) => {
	await serve(page, song({ instrumental: true }));
	await page.goto('/songs/5');
	await expect(page.getByText('Instrumental')).toBeVisible();
	await expect(page.getByText('Stub', { exact: true })).toHaveCount(0);
});
