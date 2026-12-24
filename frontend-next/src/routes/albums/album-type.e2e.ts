import { expect, test, type Page } from '@playwright/test';
import type { AlbumDetail } from '#lib/api/client.js';

// The type of a stub album with no type of its own is the word "Stub" in the place of the dash; when a stub does have
// a type, the state stands beside the title instead, so the page says it exactly once.

const when = '2026-01-01T00:00:00Z';

const album = (over: Partial<AlbumDetail>): AlbumDetail => ({
	id: 7,
	genius_id: 70,
	name: 'Record',
	base_name: 'Record',
	variant: null,
	disambiguator: null,
	album_type: null,
	import_state: 'full',
	language: null,
	release_date: '2012-10-22',
	release_date_precision: 'day',
	is_released: true,
	description: null,
	genius_url: null,
	cover_url: null,
	cover_thumbnail_url: null,
	cover_primary_color: null,
	cover_secondary_color: null,
	created_at: when,
	updated_at: when,
	description_dom: null,
	description_refs: [],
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
	covers: [],
	edited: [],
	tracks_count: 0,
	discs_count: 1,
	genres: [],
	tags: [],
	credits: [],
	related: [],
	appears_on: [],
	imports: [],
	history: [],
	...over
});

async function serve(page: Page, detail: AlbumDetail) {
	await page.route('**/api/v1/**', (route) => {
		const path = new URL(route.request().url()).pathname.replace('/api/v1', '');
		if (path === '/me')
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		if (path === '/albums/7/tracks') return route.fulfill({ json: [] });
		if (path === '/albums/7/neighbors')
			return route.fulfill({ json: { previous: null, next: null } });
		if (path === '/albums/7/videos') return route.fulfill({ json: [] });
		return route.fulfill({ json: detail });
	});
}

const typeValue = (page: Page) => page.locator('dt:text-is("Type") + dd');

test('a stub with no type says Stub in the place of the dash', async ({ page }) => {
	await serve(page, album({ import_state: 'stub' }));
	await page.goto('/albums/7');
	await expect(typeValue(page)).toHaveText('Stub');
	await expect(page.getByText('Stub: not imported in full')).toHaveCount(0);
});

test('a full album with no type keeps the dash', async ({ page }) => {
	await serve(page, album({}));
	await page.goto('/albums/7');
	await expect(typeValue(page)).toHaveText('—');
	await expect(page.getByText('Stub', { exact: true })).toHaveCount(0);
});

test('a stub with a type keeps the type, and the state stands beside the title', async ({
	page
}) => {
	await serve(page, album({ import_state: 'stub', album_type: 'ep' }));
	await page.goto('/albums/7');
	await expect(typeValue(page)).toHaveText('EP');
	await expect(page.getByText('Stub: not imported in full')).toBeVisible();
});
