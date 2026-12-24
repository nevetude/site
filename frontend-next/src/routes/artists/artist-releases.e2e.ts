import { expect, test, type Page } from '@playwright/test';
import type { ArtistAlbum, ArtistDetail, ArtistSong } from '#lib/api/client.js';

// The API is answered here, not by the backend: the Releases block is looked at with a multi-single
// release and a song no album holds. (The fixtures are typed with the generated types, so they follow the API.)

const when = '2026-01-01T00:00:00Z';

const artist: ArtistDetail = {
	id: 1,
	genius_id: 11,
	name: 'Ann',
	base_name: 'Ann',
	disambiguator: null,
	artist_type: 'person',
	import_state: 'full',
	description: null,
	genius_url: null,
	cover_url: null,
	is_verified: false,
	is_meme_verified: false,
	followers_count: 5,
	created_at: when,
	updated_at: when,
	description_dom: null,
	description_refs: [],
	real_name: null,
	born: null,
	died: null,
	links: [],
	aliases: [],
	nicknames: [],
	edited: [],
	members: [],
	groups: [],
	songs_count: 2,
	albums_count: 2,
	song_roles: [{ role: 'Artist', works: 2 }],
	album_roles: [{ role: 'Artist', works: 2 }],
	appearance_roles: [],
	collaboration_roles: [],
	series: [],
	genres: [],
	imports: [],
	history: []
};

const release = (id: number, base_name: string, album_type: string): ArtistAlbum => ({
	id,
	genius_id: id * 10,
	base_name,
	variant: null,
	album_type,
	release_date: '2020-05-17',
	release_date_precision: 'day',
	is_released: true,
	cover_url: null,
	cover_thumbnail_url: null,
	cover_explicit: false,
	genius_url: null,
	tracks_count: 2,
	view_count: 100,
	import_state: 'full',
	artists: ['Ann'],
	labels: [],
	roles: ['Artist']
});

const single: ArtistSong = {
	id: 5,
	genius_id: 50,
	base_name: 'Loose Tune',
	variant: null,
	release_date: '2021-03-01',
	release_date_precision: 'day',
	cover_thumbnail_url: 'data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==',
	explicit: true,
	genius_url: null,
	view_count: 42,
	genre: null,
	album: null,
	import_state: 'full',
	artists: ['Ann'],
	roles: ['Artist'],
	producers: []
};

const undated: ArtistSong = {
	...single,
	id: 6,
	genius_id: 60,
	base_name: 'Undated Tune',
	release_date: null,
	release_date_precision: null
};

const block = (page: Page, name = 'Releases') =>
	page.locator('section').filter({ has: page.getByRole('heading', { name, exact: true }) });

async function serve(
	page: Page,
	albums = true,
	songs = [single, undated],
	options: {
		appearances?: ArtistAlbum[];
		guestSongs?: ArtistSong[];
		series?: ArtistDetail['series'];
		own?: ArtistAlbum[];
	} = {}
) {
	await page.route('**/api/v1/**', (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace('/api/v1', '');
		if (path === '/me') {
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		}
		if (path === '/artists/1') {
			const appearances = options.appearances ?? [];
			const roles = [...new Set(appearances.flatMap((album) => album.roles))];
			return route.fulfill({
				json: {
					...artist,
					appearance_roles: roles.map((role) => ({
						role,
						works: appearances.filter((album) => album.roles.includes(role)).length
					})),
					series: options.series ?? []
				}
			});
		}
		const albumId = path.match(/^\/albums\/(\d+)$/)?.[1];
		if (albumId) {
			return route.fulfill({
				json: {
					id: Number(albumId),
					genius_id: Number(albumId) * 10,
					name: `Record ${albumId}`,
					base_name: `Record ${albumId}`,
					variant: null,
					disambiguator: null,
					album_type: 'album',
					import_state: 'full',
					language: null,
					release_date: '2020-05-17',
					release_date_precision: 'day',
					is_released: true,
					description: null,
					description_dom: null,
					description_refs: [],
					genius_url: null,
					cover_url: null,
					cover_thumbnail_url: null,
					cover_primary_color: null,
					cover_secondary_color: null,
					created_at: when,
					updated_at: when,
					artists: [
						{
							id: 1,
							genius_id: 11,
							base_name: 'Ann',
							cover_url: null,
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
					history: []
				}
			});
		}
		if (/^\/albums\/\d+\/(tracks|videos)$/.test(path)) {
			return route.fulfill({ json: [] });
		}
		if (/^\/albums\/\d+\/neighbors$/.test(path)) {
			return route.fulfill({ json: { previous: null, next: null } });
		}
		const appearsOn = url.searchParams.get('primary') === 'false';
		if (path === '/artists/1/albums') {
			const items = (
				appearsOn
					? (options.appearances ?? [])
					: albums
						? (options.own ?? [
								release(7, 'Record', 'album'),
								release(8, 'Two Tracks', 'multi_single')
							])
						: []
			).filter(
				(item) =>
					(url.searchParams.get('include_unreleased') === 'true' || item.is_released !== false) &&
					url.searchParams.getAll('roles').every((role) => item.roles.includes(role))
			);
			return route.fulfill({ json: { items, total: items.length } });
		}
		if (path === '/artists/1/songs') {
			const items =
				url.searchParams.get('singles') === 'true'
					? (appearsOn ? (options.guestSongs ?? []) : songs).filter((item) =>
							url.searchParams.getAll('roles').every((role) => item.roles.includes(role))
						)
					: [];
			return route.fulfill({ json: { items, total: items.length } });
		}
		return route.fulfill({ json: { items: [], total: 0 } });
	});
}

test('the singles of the artist stand as their own category of song cards', async ({ page }) => {
	await serve(page);
	await page.goto('/artists/1');

	const releases = page.locator('section', {
		has: page.getByRole('heading', { name: 'Releases' })
	});
	await expect(releases.getByRole('heading', { name: 'Singles', exact: true })).toBeVisible();
	await expect(releases.getByRole('heading', { name: 'Maxi-Singles' })).toBeVisible();
	await expect(releases.getByRole('heading', { level: 3 })).toHaveText([
		'Albums',
		'Maxi-Singles',
		'Singles'
	]);

	// The single is a song: its card leads to the page of the song, not of an album.
	const card = releases.locator('a[href="/songs/5"]');
	await expect(card).toContainText('Loose Tune');
	await expect(card).toContainText('Ann');
	await expect(card).not.toContainText('Tracks'); // a song has no count of tracks

	// An explicit song shows its cover as it is, with the mark beside the title, not blurred under an eye.
	await expect(card.locator('img')).not.toHaveClass(/blur/);
	await expect(card.getByRole('img', { name: 'Explicit' })).toBeVisible();

	// The multi-single release stays a release of its own kind, apart from the songs.
	const multi = releases.locator('a[href="/albums/8"]');
	await expect(multi).toContainText('Two Tracks');
	await expect(releases.locator('a[href="/albums/7"]')).toContainText('Record');
});

test('a song released separately from its album appears in Singles in both views', async ({
	page
}) => {
	await serve(page, true, [{ ...single, album: 'Record', release_date: '2020-05-01' }]);
	await page.goto('/artists/1');
	const category = page.locator('section[class~="group/category"]').filter({
		has: page.getByRole('heading', { name: 'Singles', exact: true })
	});
	const card = category.locator('a[href="/songs/5"]');
	await expect(card).toContainText('Loose Tune');
	await expect(page.locator('a[href="/albums/7"]')).toContainText('Record');
	await block(page).getByRole('button', { name: /Rows/ }).click();
	await expect(card).toContainText('1 May 2020');
	await expect(card.locator('img')).toHaveCSS('filter', 'none');
});

test('the singles follow the rows view like the releases do', async ({ page }) => {
	await serve(page);
	await page.goto('/artists/1');

	await block(page).getByRole('button', { name: /Rows/ }).click();
	const card = page.locator('a[href="/songs/5"]');
	await expect(card).toContainText('Loose Tune');
	await expect(card).toContainText('2021'); // the full date of the song, as a release row shows it
});

test('an artist with no albums still shows its singles', async ({ page }) => {
	await serve(page, false);
	await page.goto('/artists/1');

	await expect(page.getByRole('heading', { name: 'Singles', exact: true })).toBeVisible();
	await expect(page.locator('a[href="/songs/5"]')).toContainText('Loose Tune');
	await expect(block(page).getByText('No releases')).toHaveCount(0);
});

test('Singles Unreleased adds undated songs independently of the album toggle', async ({
	page
}) => {
	await serve(page);
	const errors: string[] = [];
	page.on('pageerror', (error) => errors.push(error.message));
	await page.goto('/artists/1');

	const category = page.locator('section[class~="group/category"]').filter({
		has: page.getByRole('heading', { name: 'Singles', exact: true })
	});
	const toggle = category.getByRole('button', { name: 'Unreleased', exact: true });
	await expect(toggle).toHaveAttribute('aria-pressed', 'false');
	await expect(category.locator('a[href="/songs/5"]')).toBeVisible();
	await expect(category.locator('a[href="/songs/6"]')).toHaveCount(0);

	await page.getByRole('button', { name: 'Unreleased', exact: true }).first().click();
	await expect(toggle).toHaveAttribute('aria-pressed', 'false');
	await expect(category.locator('a[href="/songs/6"]')).toHaveCount(0);
	await toggle.click();
	await expect(toggle).toHaveAttribute('aria-pressed', 'true');
	await expect(category.locator('a')).toHaveCount(2);
	await block(page).getByRole('button', { name: /Rows/ }).click();
	await expect(category.locator('a[href="/songs/6"]')).toContainText('No date');
	await toggle.click();
	await expect(category.locator('a[href="/songs/6"]')).toHaveCount(0);
	await expect(category.locator('a[href="/songs/5"]')).toBeVisible();
	expect(errors).toEqual([]);
});

test('Singles toggle stays reachable when every song has no release date', async ({ page }) => {
	await serve(page, false, [undated]);
	await page.goto('/artists/1');
	await expect(page.getByRole('heading', { name: 'Singles', exact: true })).toBeVisible();
	await expect(page.locator('a[href="/songs/6"]')).toHaveCount(0);
	const toggle = block(page).getByRole('button', { name: 'Unreleased', exact: true }).last();
	await toggle.click();
	await expect(page.locator('a[href="/songs/6"]')).toBeVisible();
	await toggle.click();
	await expect(toggle).toBeVisible();
	await expect(page.locator('a[href="/songs/6"]')).toHaveCount(0);
});

test('Appears on follows Series and groups other artists releases independently', async ({
	page
}, testInfo) => {
	const appearances = [
		{ ...release(20, 'Guest Album', 'album'), artists: ['Bob'], roles: ['Featured'] },
		{ ...release(21, 'Guest EP', 'ep'), artists: ['Bob'], roles: ['Featured'] },
		{ ...release(22, 'Guest Multi', 'multi_single'), artists: ['Bob'], roles: ['Featured'] }
	];
	const guest = {
		...single,
		id: 25,
		base_name: 'Guest Single',
		artists: ['Bob'],
		roles: ['Featured']
	};
	await serve(page, true, [single], {
		appearances,
		guestSongs: [guest],
		series: [{ id: 1, name: 'Collection', albums: [release(7, 'Record', 'album')] }]
	});
	const errors: string[] = [];
	page.on('pageerror', (error) => errors.push(error.message));
	await page.goto('/artists/1');
	const own = block(page);
	const appears = block(page, 'Appears on');
	await expect(page.locator('h2').filter({ hasText: /^(Releases|Series|Appears on)$/ })).toHaveText(
		['Releases', 'Series', 'Appears on']
	);
	await expect(appears.getByRole('heading', { level: 3 })).toHaveText([
		'Albums',
		'EPs',
		'Maxi-Singles',
		'Singles'
	]);
	await expect(appears.locator('a[href="/albums/20"]')).toContainText('Bob');
	await expect(appears.locator('a[href="/songs/25"]')).toContainText('Guest Single');
	await expect(appears.locator('a[href="/albums/7"]')).toHaveCount(0);
	await expect(own.locator('a[href="/albums/20"]')).toHaveCount(0);
	await appears.getByRole('button', { name: /Rows/ }).click();
	await expect(appears.locator('a[href="/albums/20"]')).toContainText('2 Tracks');
	await expect(own.locator('a[href="/albums/7"]')).not.toContainText('Tracks');
	await appears.getByRole('button', { name: 'Sort by' }).click();
	const sorted = page.waitForRequest((request) => {
		const url = new URL(request.url());
		return (
			url.pathname.endsWith('/artists/1/albums') &&
			url.searchParams.get('primary') === 'false' &&
			url.searchParams.get('sort') === 'views'
		);
	});
	await page.getByRole('option', { name: 'Views', exact: true }).click();
	await sorted;
	await expect(own.getByRole('button', { name: 'Sort by' })).toContainText('Released');
	await appears.screenshot({ path: testInfo.outputPath('appears-on.png') });
	expect(errors).toEqual([]);
});

test('Appears on keeps its own unreleased and role filters', async ({ page }) => {
	await serve(page, true, [single], {
		appearances: [
			{ ...release(20, 'Guest Album', 'album'), artists: ['Bob'], roles: ['Featured'] },
			{
				...release(21, 'Future Album', 'album'),
				artists: ['Bob'],
				roles: ['Producer'],
				is_released: false
			}
		],
		guestSongs: [
			{ ...undated, id: 25, base_name: 'Undated Guest', artists: ['Bob'], roles: ['Featured'] }
		]
	});
	await page.goto('/artists/1');
	const own = block(page);
	const appears = block(page, 'Appears on');
	const albumToggle = appears.getByRole('button', { name: 'Unreleased', exact: true }).first();
	const songToggle = appears.getByRole('button', { name: 'Unreleased', exact: true }).last();
	await expect(appears.locator('a[href="/albums/20"]')).toBeVisible();
	await expect(appears.locator('a[href="/albums/21"]')).toHaveCount(0);
	await expect(appears.locator('a[href="/songs/25"]')).toHaveCount(0);
	await albumToggle.click();
	await expect(appears.locator('a[href="/albums/21"]')).toBeVisible();
	await expect(songToggle).toHaveAttribute('aria-pressed', 'false');
	await songToggle.click();
	await expect(appears.locator('a[href="/songs/25"]')).toBeVisible();
	await expect(
		own.getByRole('button', { name: 'Unreleased', exact: true }).first()
	).toHaveAttribute('aria-pressed', 'false');
	await appears.getByRole('button', { name: /^Featured/ }).click();
	await expect(appears.locator('a[href="/albums/21"]')).toHaveCount(0);
	await expect(appears.locator('a[href="/albums/20"]')).toBeVisible();
	await expect(own.locator('a[href="/albums/7"]')).toBeVisible();
	// Only the roles of the appearances: a role of the artist's own releases is not offered here.
	await expect(appears.getByRole('button', { name: /^Artist/ })).toHaveCount(0);
	await expect(own.getByRole('button', { name: /^Artist/ })).toBeVisible();
	await appears.getByRole('button', { name: /^Producer/ }).click();
	await expect(appears.getByText('No releases')).toBeVisible();
});

test('an artist without appearances keeps an empty Appears on block', async ({ page }) => {
	await serve(page);
	await page.goto('/artists/1');
	await expect(block(page, 'Appears on').getByText('No releases')).toBeVisible();
	await expect(block(page).locator('a[href="/albums/7"]')).toBeVisible();
});

test('closed Series stands four windows in a gapless line and opens into full rows', async ({
	page
}) => {
	await serve(page, true, [single], {
		series: [
			{
				id: 1,
				name: 'Duo',
				albums: [release(7, 'Record', 'album'), release(8, 'Two Tracks', 'multi_single')]
			},
			{
				id: 2,
				name: 'Trio',
				albums: [
					release(30, 'Part I', 'album'),
					release(31, 'Part II', 'album'),
					release(32, 'Part III', 'album')
				]
			},
			{
				id: 3,
				name: 'Pair',
				albums: [release(40, 'Left', 'album'), release(41, 'Right', 'album')]
			},
			{
				id: 4,
				name: 'Quad',
				albums: [
					release(50, 'One', 'album'),
					release(51, 'Two', 'album'),
					release(52, 'Three', 'album'),
					release(53, 'Four', 'album')
				]
			}
		]
	});
	await page.goto('/artists/1');
	const series = block(page, 'Series');
	const line = series.locator('div.flex.flex-wrap');
	const windows = line.locator(':scope > div');
	await expect(windows).toHaveCount(4);

	// Four windows of two releases share the line, edge to edge: eight cards read as one row.
	const lineWidth = await line.evaluate((el) => el.clientWidth);
	const boxes = await windows.evaluateAll((els) =>
		els.map((el) => {
			const box = el.getBoundingClientRect();
			return { x: box.x, y: box.y, width: box.width };
		})
	);
	for (const box of boxes) {
		expect(Math.abs(box.y - boxes[0].y)).toBeLessThan(1);
		expect(Math.abs(box.width - lineWidth / 4)).toBeLessThan(1);
	}
	for (let i = 1; i < boxes.length; i++)
		expect(Math.abs(boxes[i].x - (boxes[i - 1].x + boxes[i - 1].width))).toBeLessThan(1);

	const trio = windows.filter({ has: page.getByRole('heading', { name: 'Trio' }) });
	const strip = trio.locator('div.grid-flow-col');
	await expect(strip.locator('a[href^="/albums/"]')).toHaveCount(3);
	// Two cards are in sight; the third waits beyond the edge.
	const closed = await strip.evaluate((el) => ({
		view: el.clientWidth,
		card: (el.children[0] as HTMLElement).getBoundingClientRect().width,
		length: el.scrollWidth
	}));
	expect(Math.abs(closed.view - 2 * closed.card)).toBeLessThan(2);
	expect(closed.length).toBeGreaterThan(closed.view);
	await trio.hover();
	await trio.getByRole('button', { name: 'Scroll right' }).click();
	const before = await strip.evaluate((el) => el.scrollLeft);
	expect(before).toBeGreaterThan(0);

	// Coming back from an album keeps the windows closed and the scrolled one where it was.
	await trio.locator('a[href="/albums/30"]').evaluate((el) => (el as HTMLElement).click());
	await expect(page).toHaveURL(/\/albums\/30$/);
	await page.goBack();
	await expect(series.getByRole('heading', { name: 'Series', exact: true })).toBeVisible();
	await expect(windows).toHaveCount(4);
	await expect.poll(() => strip.evaluate((el) => el.scrollLeft), { timeout: 5000 }).toBe(before);

	// Open, every series takes a line of its own with all its cards.
	await series.getByRole('button', { name: 'Series', exact: true }).click();
	const rows = series.locator('div.space-y-5 > div');
	await expect(rows).toHaveCount(4);
	const open = await rows.evaluateAll((els) =>
		els.map((el) => {
			const box = el.getBoundingClientRect();
			return { width: box.width, y: box.y };
		})
	);
	for (let i = 0; i < open.length; i++) {
		expect(Math.abs(open[i].width - lineWidth)).toBeLessThan(1);
		if (i) expect(open[i].y).toBeGreaterThan(open[i - 1].y);
	}
	await expect(rows.locator('a[href="/albums/32"]')).toBeVisible();
	await expect(rows.locator('a[href="/albums/53"]')).toBeVisible();
});

test('a series left alone on its line spans the line and shows eight releases', async ({
	page
}) => {
	const duos = [1, 2, 3, 4].map((n) => ({
		id: n,
		name: `Duo ${n}`,
		albums: [release(n * 10, `Left ${n}`, 'album'), release(n * 10 + 1, `Right ${n}`, 'album')]
	}));
	const long = {
		id: 5,
		name: 'Long Run',
		albums: Array.from({ length: 10 }, (_, i) => release(60 + i, `Step ${i}`, 'album'))
	};
	await serve(page, true, [single], { series: [...duos, long] });
	await page.goto('/artists/1');
	const series = block(page, 'Series');
	const line = series.locator('div.flex.flex-wrap');
	const windows = line.locator(':scope > div');
	await expect(windows).toHaveCount(5);
	const lineWidth = await line.evaluate((el) => el.clientWidth);
	const boxes = await windows.evaluateAll((els) =>
		els.map((el) => {
			const box = el.getBoundingClientRect();
			return { x: box.x, y: box.y, width: box.width };
		})
	);
	// The four windows keep their gapless line; the fifth takes the next line whole.
	for (let i = 0; i < 4; i++) {
		expect(Math.abs(boxes[i].y - boxes[0].y)).toBeLessThan(1);
		expect(Math.abs(boxes[i].width - lineWidth / 4)).toBeLessThan(1);
	}
	expect(boxes[4].y).toBeGreaterThan(boxes[0].y);
	expect(Math.abs(boxes[4].width - lineWidth)).toBeLessThan(1);

	// Eight cards in sight at the very size of the window cards; the ninth and tenth scroll in.
	const solo = windows.nth(4);
	const strip = solo.locator('div.grid-flow-col');
	await expect(strip.locator('a[href^="/albums/"]')).toHaveCount(10);
	const size = await strip.evaluate((el) => ({
		view: el.clientWidth,
		card: (el.children[0] as HTMLElement).getBoundingClientRect().width,
		length: el.scrollWidth
	}));
	const windowCard = await windows
		.nth(0)
		.locator('div.grid-flow-col')
		.evaluate((el) => (el.children[0] as HTMLElement).getBoundingClientRect().width);
	expect(Math.abs(size.card - windowCard)).toBeLessThan(1);
	expect(Math.abs(size.view - 8 * size.card)).toBeLessThan(2);
	expect(size.length).toBeGreaterThan(size.view);
	await solo.hover();
	await solo.getByRole('button', { name: 'Scroll right' }).click();
	await expect.poll(() => strip.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);

	// In the rows view the lone line holds four row cards, twice the two of a window.
	await series.getByRole('button', { name: /Rows/ }).click();
	const rowSize = await strip.evaluate((el) => ({
		view: el.clientWidth,
		card: (el.children[0] as HTMLElement).getBoundingClientRect().width
	}));
	expect(Math.abs(rowSize.view - 4 * rowSize.card)).toBeLessThan(2);
	await series.getByRole('button', { name: 'Grid', exact: true }).click();

	// Open, the lone series stands like every other: a line of its own with all its cards.
	await series.getByRole('button', { name: 'Series', exact: true }).click();
	const rows = series.locator('div.space-y-5 > div');
	await expect(rows).toHaveCount(5);
	await expect(rows.locator('a[href="/albums/69"]')).toBeVisible();
});

test('the name of a stub release leads to Genius while the card opens its page here', async ({
	page
}) => {
	const stub = {
		...release(9, 'Stub Record', 'album'),
		import_state: 'stub' as const,
		genius_url: 'https://genius.com/albums/90'
	};
	const stubSingle = {
		...single,
		import_state: 'stub' as const,
		genius_url: 'https://genius.com/songs/50'
	};
	await serve(page, true, [stubSingle], { own: [release(7, 'Record', 'album'), stub] });
	await page.goto('/artists/1');
	const releases = block(page);

	// The name is a link of its own to Genius; the card under it still leads to the page here.
	const name = releases.locator('a[href="https://genius.com/albums/90"]');
	await expect(name).toHaveAttribute('target', '_blank');
	await expect(name).toContainText('Stub Record');
	await expect(releases.locator('a[href="/albums/7"]')).toHaveCount(1); // a full card is one link
	const singles = page.locator('section[class~="group/category"]').filter({
		has: page.getByRole('heading', { name: 'Singles', exact: true })
	});
	await expect(singles.locator('a[target="_blank"]')).toHaveAttribute(
		'href',
		'https://genius.com/songs/50'
	);
	await expect(singles.locator('a[href="/songs/5"]')).toHaveCount(1);

	await releases.locator('a[href="/albums/9"]').click();
	await expect(page).toHaveURL(/\/albums\/9$/);
	await expect(page.getByRole('heading', { level: 1 })).toContainText('Record 9');
});

test('back navigation restores the filters, the opened category and the place on the page', async ({
	page
}) => {
	const many = Array.from({ length: 24 }, (_, i) => release(100 + i, `Record ${i}`, 'album'));
	await serve(page, true, [single], { own: many });
	await page.goto('/artists/1');
	const releases = block(page);
	await expect(releases.locator('a[href="/albums/100"]')).toBeVisible();

	await releases.getByRole('button', { name: /^Artist/ }).click();
	await releases.getByRole('button', { name: 'Unreleased', exact: true }).first().click();
	await releases.getByRole('button', { name: /Rows/ }).click();
	const albums = releases.getByRole('button', { name: 'Albums', exact: true });
	await albums.click();
	await expect(albums).toHaveAttribute('aria-expanded', 'true');
	await page.evaluate(() => window.scrollTo(0, 900));
	await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(500);
	const before = await page.evaluate(() => window.scrollY);

	await page.getByRole('link', { name: 'Import', exact: true }).click();
	await expect(page).toHaveURL(/\/import$/);
	await page.goBack();
	await expect(page.getByRole('heading', { level: 1 })).toContainText('Ann');

	await expect(releases.getByRole('button', { name: /^Artist/ })).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	await expect(
		releases.getByRole('button', { name: 'Unreleased', exact: true }).first()
	).toHaveAttribute('aria-pressed', 'true');
	await expect(releases.getByRole('button', { name: /Rows/ })).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	await expect(releases.getByRole('button', { name: 'Albums', exact: true })).toHaveAttribute(
		'aria-expanded',
		'true'
	);
	await expect(releases.locator('a[href="/albums/123"]')).toBeVisible();
	await expect
		.poll(() => page.evaluate(() => window.scrollY), { timeout: 5000 })
		.toBeGreaterThan(before - 50);

	// The same holds when the reader goes into an album and comes back. The link is pressed without
	// scrolling it into view first, so the place on the page stays the one to restore.
	await releases.locator('a[href="/albums/100"]').evaluate((el) => (el as HTMLElement).click());
	await expect(page).toHaveURL(/\/albums\/100$/);
	await expect(page.getByRole('heading', { level: 1 })).toContainText('Record 100');
	await page.goBack();
	await expect(page.getByRole('heading', { level: 1 })).toContainText('Ann');
	await expect(releases.getByRole('button', { name: /^Artist/ })).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	await expect(releases.getByRole('button', { name: 'Albums', exact: true })).toHaveAttribute(
		'aria-expanded',
		'true'
	);
	await expect
		.poll(() => page.evaluate(() => window.scrollY), { timeout: 5000 })
		.toBeGreaterThan(before - 50);
});
