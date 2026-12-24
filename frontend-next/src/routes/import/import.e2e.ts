import { expect, test } from '@playwright/test';

const hit = (genius_id: number, name: string, artist_id: number | null = null) => ({
	genius_id,
	name,
	image_url: null,
	url: `https://genius.com/artists/${genius_id}`,
	aliases: [],
	db_state: null,
	artist_id
});

const member = (genius_id: number, name: string) => ({
	artist: {
		id: genius_id + 1,
		genius_id,
		base_name: name,
		cover_url: null,
		genius_url: null,
		artist_type: null,
		import_state: 'full'
	},
	starts_on: '2017-01-01',
	starts_precision: 'year',
	ends_on: null,
	ends_precision: null,
	has_left: false,
	start: null,
	end: null,
	roles: ['vocals']
});

const artistRef = (id: number, genius_id: number, name: string) => ({
	id,
	genius_id,
	base_name: name,
	cover_url: null,
	genius_url: null,
	artist_type: null,
	import_state: 'full'
});

const rosterMember = (
	name: string,
	roles: string[],
	start: string | null = null,
	end: string | null = null,
	has_left = false
) => ({
	name,
	aliases: [],
	roles,
	unknown_roles: [],
	start,
	end,
	active: null,
	has_left,
	years: start && end ? `${start}–${end}` : (start ?? '?')
});

const artistDetail = (
	id: number,
	genius_id: number,
	name: string,
	artist_type: string | null,
	members: ReturnType<typeof member>[]
) => ({
	id,
	genius_id,
	name,
	base_name: name,
	disambiguator: null,
	artist_type,
	import_state: 'full',
	description: null,
	real_name: null,
	genius_url: null,
	cover_url: null,
	members,
	groups: []
});

test('the import page opens with the search field and the three columns', async ({ page }) => {
	await page.goto('/import');
	await expect(page.getByLabel('Find an artist')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Search' })).toBeHidden();
	await expect(page.getByRole('button', { name: 'Import', exact: true })).toBeHidden();
	await expect(page.getByRole('heading', { name: 'Artists' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Albums' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Songs' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Statistics' })).toBeVisible();
});

test('a press on the empty field shows the previous searches, and one repeats the search', async ({
	page
}) => {
	await page.addInitScript(() =>
		localStorage.setItem('import-searches', JSON.stringify(['bladee', 'bones']))
	);
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee')] })
	);
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').click();
	const previous = page.getByRole('list', { name: 'Previous searches' });
	await expect(previous.getByRole('button', { name: 'bladee' })).toBeVisible();
	await expect(previous.getByRole('button', { name: 'bones' })).toBeVisible();
	await previous.getByRole('button', { name: 'bladee' }).click();
	await expect(page.getByLabel('Find an artist')).toHaveValue('bladee');
	await expect(
		page.getByRole('list', { name: 'Found' }).getByRole('button', { name: /Bladee/ })
	).toBeVisible();
});

test('the search window shows ten artists without scrolling, and the ten last searches at once', async ({
	page
}) => {
	const names = Array.from({ length: 12 }, (_, index) => `artist ${index + 1}`);
	const searches = Array.from({ length: 12 }, (_, index) => `search ${index + 1}`);
	await page.addInitScript(
		(stored) => localStorage.setItem('import-searches', JSON.stringify(stored)),
		searches
	);
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: names.map((name, index) => hit(1000 + index, name)) })
	);
	await page.goto('/import');
	await page.waitForLoadState('networkidle');

	await page.getByLabel('Find an artist').click();
	const previous = page.getByRole('list', { name: 'Previous searches' });
	await expect(previous.getByRole('button')).toHaveCount(10);
	await expect(previous.getByRole('button').last()).toBeInViewport();

	await page.getByLabel('Find an artist').fill('artist');
	const found = page.getByRole('list', { name: 'Found' });
	await expect(found.getByRole('button')).toHaveCount(12);
	await expect(found.getByRole('button').nth(9)).toBeInViewport();
	await expect(found.getByText('1000', { exact: true })).toBeHidden();
	const field = await page.getByLabel('Find an artist').boundingBox();
	const popup = await found.boundingBox();
	expect(Math.abs((field?.width ?? 0) - (popup?.width ?? 0))).toBeLessThanOrEqual(1);
});

test('typing answers with artists live, without a search button', async ({ page }) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee')] })
	);
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('blad');
	await expect(
		page.getByRole('list', { name: 'Found' }).getByRole('button', { name: /Bladee/ })
	).toBeVisible();
});

test('pressing an artist shows their roster without an import; the Import button starts it', async ({
	page
}) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee', 7)] })
	);
	await page.route('**/api/v1/artists/7', (route) =>
		route.request().method() === 'PATCH'
			? route.fulfill({ json: {} })
			: route.fulfill({
					json: artistDetail(7, 1421, 'Bladee', 'collective', [member(210, 'Hi-C')])
				})
	);
	await page.route('**/api/v1/artists/7/members', (route) => route.fulfill({ json: [] }));
	let body: unknown = null;
	await page.route('**/api/v1/imports', (route) => {
		if (route.request().method() !== 'POST') return route.fallback();
		body = route.request().postDataJSON();
		return route.fulfill({ status: 202, json: {} });
	});
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	const field = page.getByLabel('Find an artist');
	await field.fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();
	await expect(field).toHaveValue('');
	await expect
		.poll(() => page.evaluate(() => localStorage.getItem('import-searches')))
		.toContain('bladee');

	const roster = page.getByRole('region', { name: 'The roster' });
	await expect(roster.getByText('Hi-C')).toBeVisible();
	expect(body).toBeNull();
	const found = page.getByLabel('The found artist');
	const mode = found.getByRole('button', { name: /^Import:/ });
	await expect(mode).toHaveAccessibleName('Import: Full. Press for Base.');
	await mode.click();
	await expect(mode).toHaveAccessibleName('Import: Base. Press for Full.');
	const search = await field.boundingBox();
	const artist = await found.boundingBox();
	expect((artist?.x ?? 0) > (search?.x ?? 0) + (search?.width ?? 0)).toBe(true);
	const type = page.getByRole('button', { name: /^Type:/ });
	await expect(type).toHaveAccessibleName('Type: Collective. Press for Group.');
	const modeBox = await mode.boundingBox();
	const typeBox = await type.boundingBox();
	expect(search?.height).toBe(28);
	expect(modeBox?.height).toBe(28);
	expect(typeBox?.height).toBe(28);
	expect(modeBox?.width).toBe(60);
	expect(typeBox?.width).toBe(60);
	await type.click();
	await expect(type).toHaveAccessibleName('Type: Group. Press for Label.');

	await roster.getByRole('button', { name: 'Import' }).click();
	await expect
		.poll(() => body)
		.toEqual({
			kind: 'discography',
			genius_id: 1421,
			albums_limit: null,
			mode: 'base',
			group: null
		});
});

test('an artist not in the library is read on a press, without an import job', async ({ page }) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee')] })
	);
	await page.route('**/api/v1/artists/search*', (route) => route.fulfill({ json: [] }));
	let readBody: unknown = null;
	await page.route('**/api/v1/artists/read', (route) => {
		readBody = route.request().postDataJSON();
		return route.fulfill({
			json: artistDetail(7, 1421, 'Bladee', 'collective', [member(210, 'Hi-C')])
		});
	});
	let importsCalled = false;
	await page.route('**/api/v1/imports', (route) => {
		importsCalled = true;
		return route.fulfill({ status: 202, json: {} });
	});
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();

	const found = page.getByLabel('The found artist');
	await expect(found.getByRole('link', { name: 'Bladee' })).toHaveAttribute(
		'href',
		'https://genius.com/artists/1421'
	);
	const roster = page.getByRole('region', { name: 'The roster' });
	await expect(roster.getByText('Hi-C')).toBeVisible();
	expect(readBody).toEqual({ genius_id: 1421 });
	expect(importsCalled).toBe(false);
});

test('the roster is saved, then the artist is imported', async ({ page }) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee', 7)] })
	);
	await page.route('**/api/v1/artists/7', (route) =>
		route.fulfill({
			json: artistDetail(7, 1421, 'Bladee', 'collective', [member(210, 'Hi-C')])
		})
	);
	let rosterBody: unknown = null;
	await page.route('**/api/v1/artists/7/members', (route) => {
		rosterBody = route.request().postDataJSON();
		return route.fulfill({ json: [] });
	});
	let importBody: unknown = null;
	await page.route('**/api/v1/imports', (route) => {
		importBody = route.request().postDataJSON();
		return route.fulfill({ status: 202, json: {} });
	});
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();

	const roster = page.getByRole('region', { name: 'The roster' });
	await roster.getByLabel('The year Hi-C joined').fill('2018');
	await roster.getByRole('button', { name: 'Import' }).click();
	await expect
		.poll(() => rosterBody)
		.toEqual([
			{
				member_id: 211,
				start: { date: '2018-01-01', precision: 'year' },
				end: null,
				has_left: false,
				roles: ['vocals']
			}
		]);
	await expect
		.poll(() => importBody)
		.toEqual({
			kind: 'discography',
			genius_id: 1421,
			albums_limit: null,
			mode: 'full',
			group: null
		});
});

test('an artist without members gets an empty roster that starts as Person', async ({ page }) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(9, 'Solo', 8)] })
	);
	await page.route('**/api/v1/artists/8', (route) =>
		route.request().method() === 'PATCH'
			? route.fulfill({ json: {} })
			: route.fulfill({ json: artistDetail(8, 9, 'Solo', null, []) })
	);
	await page.route('**/api/v1/imports', (route) => route.fulfill({ status: 202, json: {} }));
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('solo');
	await page.getByRole('list', { name: 'Found' }).getByRole('button', { name: /Solo/ }).click();

	const roster = page.getByRole('region', { name: 'The roster' });
	await expect(roster.getByText('No members yet.')).toBeVisible();
	const type = page.getByRole('button', { name: /^Type:/ });
	await expect(type).toHaveAccessibleName('Type: Person. Press for Collective.');
	await type.click();
	await expect(type).toHaveAccessibleName('Type: Collective. Press for Group.');
});

test('the roster text is one line below the table and grows with pasted lines', async ({
	page
}) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(9, 'Solo', 8)] })
	);
	await page.route('**/api/v1/artists/8', (route) =>
		route.fulfill({ json: artistDetail(8, 9, 'Solo', null, []) })
	);
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('solo');
	await page.getByRole('list', { name: 'Found' }).getByRole('button', { name: /Solo/ }).click();

	const roster = page.getByRole('region', { name: 'The roster' });
	const text = roster.getByRole('textbox', { name: 'The roster as text' });
	await expect(text).toBeVisible();
	const table = await roster.getByRole('table').boundingBox();
	const empty = await text.boundingBox();
	const read = await roster.getByRole('button', { name: 'Read the list' }).boundingBox();
	const start = await roster.getByRole('button', { name: 'Import', exact: true }).boundingBox();
	expect(empty!.y).toBeGreaterThanOrEqual(table!.y + table!.height);
	expect(empty!.height).toBeLessThanOrEqual(32);
	expect(read!.y).toBeGreaterThanOrEqual(empty!.y + empty!.height);
	expect(start!.y).toBeGreaterThanOrEqual(read!.y + read!.height);

	await text.fill(
		Array.from({ length: 5 }, (_, index) => `Member ${index + 1} (vocals, 2017)`).join('\n')
	);
	await expect
		.poll(async () => (await text.boundingBox())?.height ?? 0)
		.toBeGreaterThan(empty!.height + 48);
	await text.fill('');
	await expect.poll(async () => (await text.boundingBox())?.height ?? 0).toBe(empty!.height);
});

test('a pasted roster fills the table, without a hint in the field', async ({ page }) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee', 7)] })
	);
	await page.route('**/api/v1/artists/7', (route) =>
		route.fulfill({ json: artistDetail(7, 1421, 'Bladee', 'collective', []) })
	);
	await page.route('**/api/v1/roster/parse', (route) =>
		route.fulfill({
			json: [
				rosterMember('Hi-C', ['vocals'], '2017', '2021'),
				rosterMember('Krxxk', ['design'], '2018')
			]
		})
	);
	await page.route('**/api/v1/artists/search?*', (route) => {
		const name = new URL(route.request().url()).searchParams.get('q');
		const found =
			name === 'Hi-C'
				? [artistRef(21, 210, 'Hi-C')]
				: name === 'Krxxk'
					? [artistRef(22, 220, 'Krxxk')]
					: [];
		return route.fulfill({ json: found });
	});
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();

	const roster = page.getByRole('region', { name: 'The roster' });
	const text = roster.getByRole('textbox', { name: 'The roster as text' });
	await expect(text).not.toHaveAttribute('placeholder');
	await text.fill('Hi-C (vocals, 2017-21), Krxxk (design, 2018)');
	await roster.getByRole('button', { name: 'Read the list' }).click();
	await expect(roster.getByText('Hi-C')).toBeVisible();
	await expect(roster.getByText('Krxxk')).toBeVisible();
	await expect(roster.getByLabel('The year Krxxk joined')).toHaveValue('2018');
});

test('a pasted name missing from the library is found on Genius and marked as from text', async ({
	page
}) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee', 7)] })
	);
	await page.route('**/api/v1/artists/7', (route) =>
		route.fulfill({ json: artistDetail(7, 1421, 'Bladee', 'collective', []) })
	);
	await page.route('**/api/v1/roster/parse', (route) =>
		route.fulfill({
			json: [rosterMember('P on the Boards', ['vocals'], '2014')]
		})
	);
	await page.route('**/api/v1/artists/search*', (route) => route.fulfill({ json: [] }));
	await page.route('**/api/v1/artists/resolve', (route) =>
		route.fulfill({
			json: {
				...artistRef(30, 300, 'A$AP P On The Boards'),
				import_state: 'stub'
			}
		})
	);
	let rosterBody: unknown = null;
	await page.route('**/api/v1/artists/7/members', (route) => {
		rosterBody = route.request().postDataJSON();
		return route.fulfill({ json: [] });
	});
	await page.route('**/api/v1/imports', (route) => route.fulfill({ status: 202, json: {} }));
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();

	const roster = page.getByRole('region', { name: 'The roster' });
	const text = roster.getByRole('textbox', { name: 'The roster as text' });
	await text.fill('P on the Boards (vocals) (2014-present)');
	await roster.getByRole('button', { name: 'Read the list' }).click();
	await expect(roster.getByText('A$AP P On The Boards')).toBeVisible();
	await expect(roster.getByText('From text')).toBeVisible();
	await expect(roster.getByLabel('The year P on the Boards joined')).toHaveValue('2014');
	await roster.getByRole('button', { name: 'Import', exact: true }).click();
	await expect
		.poll(() => rosterBody)
		.toEqual([
			{
				member_id: 30,
				start: { date: '2014-01-01', precision: 'year' },
				end: null,
				has_left: false,
				roles: ['vocals']
			}
		]);
});

test('a member the text names again is not marked as from text', async ({ page }) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee', 7)] })
	);
	await page.route('**/api/v1/artists/7', (route) =>
		route.fulfill({
			json: artistDetail(7, 1421, 'Bladee', 'collective', [member(210, 'Hi-C')])
		})
	);
	await page.route('**/api/v1/roster/parse', (route) =>
		route.fulfill({ json: [rosterMember('Hi C', ['vocals'], '2017')] })
	);
	await page.route('**/api/v1/artists/search*', (route) => route.fulfill({ json: [] }));
	await page.route('**/api/v1/artists/resolve', (route) =>
		route.fulfill({ json: artistRef(211, 210, 'Hi-C') })
	);
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();

	const roster = page.getByRole('region', { name: 'The roster' });
	await roster.getByRole('textbox', { name: 'The roster as text' }).fill('Hi C (vocals, 2017)');
	await roster.getByRole('button', { name: 'Read the list' }).click();
	await expect(roster.getByText('Hi-C')).toBeVisible();
	await expect(roster.getByLabel('The year Hi C joined')).toHaveValue('2017');
	await expect(roster.getByText('From text')).toBeHidden();
});

test('the names Genius does not know are kept by hand and the rest stay in the table', async ({
	page
}) => {
	await page.route('**/api/v1/genius/search/artists*', (route) =>
		route.fulfill({ json: [hit(1421, 'Bladee', 7)] })
	);
	await page.route('**/api/v1/artists/7', (route) =>
		route.fulfill({ json: artistDetail(7, 1421, 'Bladee', 'collective', []) })
	);
	await page.route('**/api/v1/roster/parse', (route) =>
		route.fulfill({
			json: [rosterMember('Da$h', ['vocals'], '2012'), rosterMember('Nobody At All', ['design'])]
		})
	);
	await page.route('**/api/v1/artists/search*', (route) => route.fulfill({ json: [] }));
	await page.route('**/api/v1/artists/resolve', (route) => {
		const name = (route.request().postDataJSON() as { name: string }).name;
		const artist =
			name === 'Da$h'
				? {
						...artistRef(31, 310, 'Da$H'),
						genius_url: 'https://genius.com/artists/Da-h',
						import_state: 'stub'
					}
				: { ...artistRef(32, 0, 'Nobody At All'), genius_id: null };
		return route.fulfill({ json: artist });
	});
	let rosterBody: unknown = null;
	await page.route('**/api/v1/artists/7/members', (route) => {
		rosterBody = route.request().postDataJSON();
		return route.fulfill({ json: [] });
	});
	await page.route('**/api/v1/imports', (route) => route.fulfill({ status: 202, json: {} }));
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await page.getByLabel('Find an artist').fill('bladee');
	await page
		.getByRole('list', { name: 'Found' })
		.getByRole('button', { name: /Bladee/ })
		.click();

	const roster = page.getByRole('region', { name: 'The roster' });
	await roster.getByRole('textbox', { name: 'The roster as text' }).fill('Da$h, Nobody At All');
	await roster.getByRole('button', { name: 'Read the list' }).click();
	await expect(roster.getByText('Da$H')).toBeVisible();
	await expect(roster.getByText('From text')).toBeVisible();
	await expect(roster.getByText('Nobody At All', { exact: true })).toBeVisible();
	await expect(roster.getByText('Not on Genius')).toBeVisible();
	await expect(roster.getByText(/Genius does not know Nobody At All/)).toBeVisible();
	await roster.getByRole('button', { name: 'Import', exact: true }).click();
	await expect
		.poll(() => rosterBody)
		.toEqual([
			{
				member_id: 31,
				start: { date: '2012-01-01', precision: 'year' },
				end: null,
				has_left: false,
				roles: ['vocals']
			},
			{ member_id: 32, start: null, end: null, has_left: false, roles: ['design'] }
		]);
});

test('the statistics show the answers and the latency without server details', async ({ page }) => {
	await page.goto('/import');
	await page.waitForLoadState('networkidle');
	await expect(page.getByRole('heading', { name: 'Statistics' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Response time' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Answers' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Server' })).toBeHidden();
	await expect(page.getByRole('button', { name: 'More' })).toBeHidden();
});

test('the side panels list the entities the job reads', async ({ page }) => {
	const job = {
		id: 1,
		kind: 'discography',
		genius_id: 10,
		subject_name: 'Band',
		albums_limit: null,
		status: 'running',
		progress_done: 0,
		progress_total: null,
		message: null,
		error: null,
		result_id: null,
		created_at: '2026-01-01T00:00:00Z',
		started_at: '2026-01-01T00:00:00Z',
		finished_at: null,
		progress: null,
		requests_total: 3,
		recent_requests: []
	};
	const row = (id: number, kind: string, geniusId: number, name: string) => ({
		id,
		task_kind: kind,
		task_genius_id: geniusId,
		task_name: name,
		attempt: 1,
		url: `https://genius.com/api/${kind}s/${geniusId}`,
		status_code: 200,
		elapsed_ms: 100,
		size_bytes: 1000,
		error: null,
		created_at: '2026-01-01T00:00:00Z',
		page_url: `https://genius.com/${kind}s/${geniusId}`
	});
	await page.route('**/api/v1/imports?*', (route) => route.fulfill({ json: [job] }));
	await page.route('**/api/v1/imports/1/requests*', (route) =>
		route.fulfill({
			json: {
				items: [
					row(1, 'artist', 10, 'Band'),
					row(2, 'album', 20, 'Album X'),
					row(3, 'song', 30, 'Song Y')
				],
				total: 3,
				limit: 500,
				offset: 0
			}
		})
	);
	await page.goto('/import');
	const panel = (name: string) => page.getByRole('list', { name: `${name} of the import` });
	await expect(panel('Artists').getByRole('link', { name: 'Band' })).toBeVisible();
	await expect(panel('Albums').getByRole('link', { name: 'Album X' })).toBeVisible();
	await expect(panel('Songs').getByRole('link', { name: 'Song Y' })).toBeVisible();
});
