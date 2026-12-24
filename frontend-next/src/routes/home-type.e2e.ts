import { expect, test, type Page } from '@playwright/test';

// The card of an artist on the home page: the button of its type goes round Collective → Label → Group → Person, and the
// type it is sent on every press is what is looked at.

type ArtistType = 'person' | 'collective' | 'group' | 'label';

function card(artist_type: ArtistType) {
	return {
		id: 1,
		genius_id: 10,
		base_name: 'Band',
		cover_url: null,
		genius_url: null,
		is_verified: null,
		followers_count: null,
		tracks_count: 3,
		artist_type,
		import_state: 'full'
	};
}

async function serve(page: Page) {
	let type: ArtistType = 'person';
	const writes: { path: string; body: unknown }[] = [];
	await page.route('**/api/v1/**', (route) => {
		const request = route.request();
		const url = new URL(request.url());
		const path = url.pathname.replace('/api/v1', '');
		if (path === '/me') {
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		}
		if (request.method() === 'PATCH') {
			const body = request.postDataJSON() as { artist_type: ArtistType };
			writes.push({ path, body });
			type = body.artist_type;
			return route.fulfill({ json: {} });
		}
		if (path === '/artists') {
			// The block "Artists": the one the card of the test belongs to.
			const only = (key: string) => url.searchParams.get(key);
			const artists =
				only('import_state') === 'full' &&
				only('discography_imported') === 'false' &&
				only('is_group') === 'false';
			return route.fulfill({
				json: { items: artists ? [card(type)] : [], total: artists ? 1 : 0 }
			});
		}
		return route.fulfill({ json: [] });
	});
	return writes;
}

test('the type of an artist changes on its card, one step a press', async ({ page }) => {
	const writes = await serve(page);
	await page.goto('/');

	await page.getByRole('button', { name: 'Type: Person. Press for Collective.' }).click();
	await expect(
		page.getByRole('button', { name: 'Type: Collective. Press for Label.' })
	).toBeVisible();

	await page.getByRole('button', { name: 'Type: Collective. Press for Label.' }).click();
	await expect(page.getByRole('button', { name: 'Type: Label. Press for Group.' })).toBeVisible();

	expect(writes).toEqual([
		{ path: '/artists/1', body: { artist_type: 'collective' } },
		{ path: '/artists/1', body: { artist_type: 'label' } }
	]);
});

test('the star on a card marks the artist without opening its page', async ({ page }) => {
	const writes: { method: string; path: string; body: unknown }[] = [];
	await page.route('**/api/v1/**', (route) => {
		const request = route.request();
		const url = new URL(request.url());
		const path = url.pathname.replace('/api/v1', '');
		if (path === '/me') {
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		}
		if (request.method() === 'GET') {
			const block =
				url.searchParams.get('import_state') === 'full' &&
				url.searchParams.get('discography_imported') === 'false' &&
				url.searchParams.get('is_group') === 'false';
			const json =
				path === '/artists' ? { items: block ? [card('person')] : [], total: block ? 1 : 0 } : [];
			return route.fulfill({ json });
		}
		writes.push({ method: request.method(), path, body: request.postDataJSON() });
		return route.fulfill({ status: 204 });
	});

	await page.goto('/');
	await page.getByRole('button', { name: 'Add Band to favorites' }).click();

	await expect(page).toHaveURL('/');
	expect(writes).toEqual([{ method: 'POST', path: '/favorites', body: { genius_id: 10 } }]);
});
