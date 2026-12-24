import { expect, test, type Page } from '@playwright/test';
import type { AlbumTrack, ArtistAlbum, SongDetail } from '#lib/api/client.js';

// The arrows walk the tracklist of the song's album, the way they walk the releases of an artist on an album page:
// left to the earlier track, right to the later one, and the line beside the breadcrumbs shows both neighbors.

const when = '2026-01-01T00:00:00Z';
const ann = {
	id: 1,
	genius_id: 11,
	base_name: 'Ann',
	cover_url: null,
	genius_url: null,
	artist_type: 'person' as const,
	import_state: 'full' as const
};

const album: ArtistAlbum = {
	id: 7,
	genius_id: 70,
	base_name: 'Record',
	variant: null,
	album_type: 'album',
	release_date: '2012-10-22',
	release_date_precision: 'day',
	is_released: true,
	cover_url: null,
	cover_thumbnail_url: null,
	cover_explicit: false,
	genius_url: null,
	tracks_count: 3,
	view_count: null,
	import_state: 'full',
	artists: ['Ann'],
	labels: [],
	roles: []
};

const song = (id: number, base_name: string, position: number): SongDetail => ({
	id,
	genius_id: id * 10,
	name: base_name,
	base_name,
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
	artists: [ann],
	featured: [],
	credits: [],
	albums: [{ album, disc_number: 1, position, is_primary: true }],
	related: [],
	videos: [],
	audios: [],
	created_at: when,
	updated_at: when,
	imports: [],
	history: [],
	edited: []
});

const track = (id: number, base_name: string, position: number): AlbumTrack => ({
	id,
	song_id: id,
	disc_number: 1,
	position,
	base_name,
	variant: null,
	genius_url: null,
	cover_thumbnail_url: null,
	import_state: 'full',
	explicit: false,
	view_count: null,
	is_primary: true,
	artists: [ann],
	featured: [],
	producers: []
});

/** Answers the API of the pages; counts the reads of the tracklist. */
async function serve(page: Page) {
	let tracklistReads = 0;
	await page.route('**/api/v1/**', (route) => {
		const request = route.request();
		const path = new URL(request.url()).pathname.replace('/api/v1', '');
		if (path === '/me')
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		if (path === '/albums/7/tracks') {
			tracklistReads += 1;
			return route.fulfill({
				json: [track(4, 'First', 1), track(5, 'Tune', 2), track(6, 'Third', 3)]
			});
		}
		if (path.endsWith('/lyrics')) return route.fulfill({ json: null });
		const songs: Record<string, SongDetail> = {
			'/songs/4': song(4, 'First', 1),
			'/songs/5': song(5, 'Tune', 2),
			'/songs/6': song(6, 'Third', 3)
		};
		return route.fulfill({ json: songs[path] ?? [] });
	});
	return () => tracklistReads;
}

test('the arrows walk the tracklist of the album, and the line shows the neighbors', async ({
	page
}) => {
	const reads = await serve(page);
	await page.goto('/songs/5');
	const line = page.getByRole('navigation', { name: 'Tracks of the album' });
	await expect(line.getByRole('link', { name: 'First' })).toHaveAttribute('href', '/songs/4');
	await expect(line.getByRole('link', { name: 'Third' })).toHaveAttribute('href', '/songs/6');
	await expect(line).not.toContainText('Tune'); // the page itself is not on the line anymore

	// The line never crosses the left edge of the column of the rating beside it.
	const edges = await page.evaluate(() => {
		const nav = document.querySelector('nav[aria-label="Tracks of the album"]')!;
		const column = document.querySelector('div.order-4')!;
		return {
			nav: nav.getBoundingClientRect().left,
			column: column.getBoundingClientRect().left
		};
	});
	expect(edges.nav).toBeGreaterThanOrEqual(edges.column - 1);

	await page.keyboard.press('ArrowRight');
	await expect(page).toHaveURL(/\/songs\/6$/);
	await expect(line.getByRole('link', { name: 'Tune' })).toHaveAttribute('href', '/songs/5');
	await expect(line.getByRole('link')).toHaveCount(1); // the last track has no later one

	await page.keyboard.press('ArrowLeft');
	await expect(page).toHaveURL(/\/songs\/5$/);
	await page.keyboard.press('ArrowLeft');
	await expect(page).toHaveURL(/\/songs\/4$/);
	await expect(line.getByRole('link')).toHaveCount(1); // the first track has no earlier one
	await page.keyboard.press('ArrowLeft');
	await expect(page).toHaveURL(/\/songs\/4$/); // nowhere to go, the page stays

	await page.keyboard.press('ArrowRight');
	await expect(page).toHaveURL(/\/songs\/5$/);
	await page.keyboard.press('ArrowRight');
	await expect(page).toHaveURL(/\/songs\/6$/);
	expect(reads()).toBe(1); // the tracklist was read once for the whole walk
});

test('the arrows do not walk while something is typed', async ({ page }) => {
	await serve(page);
	await page.goto('/songs/5');
	await page.getByRole('button', { name: 'Edit the page' }).click();
	await page.getByLabel('Title', { exact: true }).click();
	await page.keyboard.press('ArrowLeft');
	await expect(page).toHaveURL(/\/songs\/5$/);
	await page.getByRole('button', { name: 'Cancel' }).click();
	await page.keyboard.press('ArrowLeft');
	await expect(page).toHaveURL(/\/songs\/4$/); // after Cancel the arrows walk again
});

test('the arrow of a side is part of its link: a click on it walks, and the hover lights both', async ({
	page
}) => {
	await serve(page);
	await page.goto('/songs/5');
	const line = page.getByRole('navigation', { name: 'Tracks of the album' });
	const left = line.getByRole('link', { name: 'First' });
	const name = left.locator('span.truncate');
	const arrow = left.locator('svg');
	const color = (el: typeof name) => el.evaluate((node) => getComputedStyle(node).color);

	const atRest = await color(name);
	await left.hover();
	await page.waitForTimeout(250); // the color transition settles
	const lit = await color(name);
	expect(lit).not.toBe(atRest);
	expect(await color(arrow)).toBe(lit); // the arrow lights up with the name, as one link

	await arrow.click();
	await expect(page).toHaveURL(/\/songs\/4$/);
	await line.getByRole('link', { name: 'Tune' }).locator('svg').click();
	await expect(page).toHaveURL(/\/songs\/5$/);
});
