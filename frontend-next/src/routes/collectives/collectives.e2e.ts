import { expect, test, type Page } from '@playwright/test';

// The API is answered here: the list of collectives, the type changed on a card, and an entry that the library lost.

type Card = {
	genius_id: number;
	artist_id: number | null;
	base_name: string;
	cover_url: string | null;
	kind?: 'group' | 'artist';
};

const band: Card = { genius_id: 10, artist_id: 1, base_name: 'Band', cover_url: null };
const crew: Card = { genius_id: 11, artist_id: null, base_name: 'Crew', cover_url: null };

/** Answers the API; a write takes its card off the list, as the server does. */
async function serve(page: Page, cards: Card[]) {
	const writes: Record<string, unknown> = {};
	await page.route('**/api/v1/**', (route) => {
		const request = route.request();
		const path = new URL(request.url()).pathname.replace('/api/v1', '');
		if (path === '/me') {
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		}
		if (request.method() === 'GET') {
			return route.fulfill({ json: path === '/collectives' ? cards : [] });
		}
		const body = request.postData();
		writes[`${request.method()} ${path}`] = body ? JSON.parse(body) : null;
		const id = Number(path.split('/').pop());
		const at = cards.findIndex((card) =>
			request.method() === 'PATCH' ? card.artist_id === id : card.genius_id === id
		);
		if (at >= 0) cards.splice(at, 1);
		return request.method() === 'DELETE'
			? route.fulfill({ status: 204 })
			: route.fulfill({ json: {} });
	});
	return writes;
}

test('the list shows an artist of the library and one it lost', async ({ page }) => {
	await serve(page, [band, crew]);

	await page.goto('/');
	await page.getByRole('link', { name: 'Lists' }).click();

	await expect(page.getByRole('heading', { name: 'Collectives' })).toBeVisible();
	await expect(page.getByText('Band')).toBeVisible();
	await expect(page.getByText('Crew')).toBeVisible();
	await expect(page.getByText('Not in the library')).toBeVisible();
});

test('the type of a collective is changed on its card, and the card leaves the list after a reload', async ({
	page
}) => {
	const writes = await serve(page, [band, crew]);
	await page.goto('/collectives');

	await page.getByRole('button', { name: 'Type: Collective. Press for Label.' }).click();

	expect(writes['PATCH /artists/1']).toEqual({ artist_type: 'label' });
	// The list is not read again on the press: the card stays, with its new type, until the page is reloaded.
	await expect(page.getByRole('button', { name: 'Type: Label. Press for Group.' })).toBeVisible();
	await expect(page.getByText('Band')).toBeVisible();

	await page.reload();
	await expect(page.getByText('Band')).toHaveCount(0);
	await expect(page.getByText('Crew')).toBeVisible();
});

test('an entry the library lost is taken off the list', async ({ page }) => {
	const writes = await serve(page, [band, crew]);
	await page.goto('/collectives');

	await page.getByRole('button', { name: 'Remove Crew from the list' }).click();

	expect(writes['DELETE /collectives/11']).toBe(null);
	await expect(page.getByText('Crew')).toHaveCount(0);
	await expect(page.getByText('Band')).toBeVisible();
});

test('an empty list says how a collective is made', async ({ page }) => {
	await serve(page, []);
	await page.goto('/collectives');

	await expect(page.getByText('No collectives yet')).toBeVisible();
});

test('favorites stand in their own categories, can be reordered and removed', async ({ page }) => {
	const cards: Card[] = [
		{ genius_id: 1, artist_id: 1, base_name: 'Ants', cover_url: null, kind: 'artist' },
		{ genius_id: 2, artist_id: 2, base_name: 'Zebra', cover_url: null, kind: 'artist' },
		{ genius_id: 3, artist_id: 3, base_name: 'Crew', cover_url: null, kind: 'group' }
	];
	const writes: Record<string, unknown> = {};
	await page.route('**/api/v1/**', (route) => {
		const request = route.request();
		const path = new URL(request.url()).pathname.replace('/api/v1', '');
		if (path === '/me') {
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		}
		if (request.method() === 'GET') {
			return route.fulfill({ json: path === '/favorites' ? cards : [] });
		}
		const body = request.postData();
		writes[`${request.method()} ${path}`] = body ? JSON.parse(body) : null;
		if (request.method() === 'DELETE')
			cards.splice(
				cards.findIndex((c) => c.genius_id === Number(path.split('/').pop())),
				1
			);
		return route.fulfill({ status: 204 });
	});

	await page.goto('/collectives');

	await expect(page.getByRole('heading', { name: 'Lists' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Collectives' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Groups' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Artists' })).toBeVisible();
	await expect(page.getByRole('list').nth(0).getByText('Crew')).toBeVisible();
	await expect(page.getByRole('list').nth(1).getByText('Ants')).toBeVisible();

	const artists = page.getByRole('list').nth(1).getByRole('listitem');
	await artists.first().dragTo(artists.last());
	await expect.poll(() => writes['PUT /favorites/order']).toEqual({ kind: 'artist', ids: [2, 1] });
	await expect(page.getByRole('list').nth(0).getByText('Crew')).toBeVisible();

	await page.getByRole('button', { name: 'Remove Zebra from favorites' }).click();
	await expect.poll(() => writes['DELETE /favorites/2']).toBe(null);
});
