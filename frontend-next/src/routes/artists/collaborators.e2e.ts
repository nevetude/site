import { expect, test, type Page } from '@playwright/test';
import type { ArtistDetail, CollaboratorOut, MemberOut } from '#lib/api/client.js';

// The API is answered here, not by the backend: the Collaborations block is looked at with a featured
// artist, a member of the group and a stub. (The fixtures are typed with the generated types, so they
// follow the API.)

const when = '2026-01-01T00:00:00Z';

const person = (id: number, base_name: string) => ({
	id,
	genius_id: id * 10,
	base_name,
	cover_url: null,
	genius_url: null,
	artist_type: 'person' as const,
	import_state: 'full' as const
});

const member: MemberOut = {
	artist: person(3, 'Member'),
	starts_on: null,
	starts_precision: null,
	ends_on: null,
	ends_precision: null,
	has_left: false,
	start: null,
	end: null,
	roles: []
};

const artist: ArtistDetail = {
	id: 1,
	genius_id: 11,
	name: 'Ann',
	base_name: 'Ann',
	disambiguator: null,
	artist_type: 'group',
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
	members: [member],
	groups: [],
	songs_count: 0,
	albums_count: 0,
	song_roles: [],
	album_roles: [],
	appearance_roles: [],
	collaboration_roles: [
		{ role: 'Writer', artists: 1 },
		{ role: 'Producer', artists: 1 },
		{ role: 'Featured', artists: 1 },
		{ role: 'Artist', artists: 2 }
	],
	series: [],
	genres: [],
	imports: [],
	history: []
};

const collaborators: CollaboratorOut[] = [
	{
		artist: person(2, 'Feat'),
		roles: ['Featured', 'Artist'],
		songs: 2,
		latest: '2021-06-01'
	},
	{
		artist: person(3, 'Member'),
		roles: ['Artist'],
		songs: 1,
		latest: '2019-01-01'
	},
	{
		artist: {
			...person(4, 'Stub Guest'),
			import_state: 'stub',
			genius_url: 'https://genius.com/stub-guest'
		},
		roles: ['Writer', 'Producer'],
		songs: 3,
		latest: null
	}
];

async function serve(page: Page, roles = artist.collaboration_roles, members = artist.members) {
	await page.route('**/api/v1/**', (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace('/api/v1', '');
		if (path === '/me') {
			return route.fulfill({ json: { id: 1, login: 'admin', role: 'admin', can_edit: true } });
		}
		if (path === '/artists/1') {
			return route.fulfill({ json: { ...artist, collaboration_roles: roles, members } });
		}
		if (path === '/artists/1/collaborators') {
			const roles = url.searchParams.getAll('roles');
			const hideMembers = url.searchParams.get('hide_members') === 'true';
			const items = collaborators.filter(
				(row) =>
					roles.every((role) => row.roles.includes(role)) && (!hideMembers || row.artist.id !== 3)
			);
			return route.fulfill({ json: { items, total: items.length } });
		}
		return route.fulfill({ json: { items: [], total: 0 } });
	});
}

const block = (page: Page) =>
	page.locator('section', {
		has: page.getByRole('heading', { name: 'Collaborations', exact: true })
	});

test('the block stands between the videos and the songs and shows the shared songs of each artist', async ({
	page
}) => {
	await serve(page);
	await page.goto('/artists/1');

	// No clips, so the Videos block is not on the page; Collaborations comes before the songs.
	await expect(page.locator('h2')).toHaveText([
		'Releases',
		'Appears on',
		'Collaborations',
		'Songs'
	]);

	// The Members toggle stands in the header, before the sorting; the flags start with Artist, Featured and
	// Producer, then the rest.
	await expect(
		block(page).locator('header').getByRole('button', { name: 'Members', exact: true })
	).toBeVisible();
	await expect(block(page).locator('[data-role-filter] button[aria-pressed]')).toHaveText([
		'Artist 2',
		'Featured 1',
		'Producer 1',
		'Writer 1'
	]);

	const feat = block(page).locator('a[href="/artists/2"]');
	await expect(feat).toContainText('Feat');
	await expect(feat).toContainText('Artist · Featured');
	await expect(feat).toContainText('2 shared songs · 2021');
	// The members of the group are left out by default: the Members block shows them already.
	await expect(block(page).locator('a[href="/artists/3"]')).toHaveCount(0);

	// A stub has no page here: the name leads to Genius, the card still leads to its page, and the badge says so.
	const stub = block(page).locator('a[href="https://genius.com/stub-guest"]');
	await expect(stub).toHaveText('Stub Guest');
	await expect(block(page).locator('a[href="/artists/4"]')).toHaveCount(1);
	await expect(block(page).getByText('Stub', { exact: true })).toBeVisible();
});

test('a role chip asks for the collaborators with every chosen role', async ({ page }) => {
	await serve(page);
	await page.goto('/artists/1');
	const requested = page.waitForRequest((request) => {
		const url = new URL(request.url());
		return (
			url.pathname.endsWith('/artists/1/collaborators') &&
			url.searchParams.getAll('roles').join() === 'Writer'
		);
	});

	await block(page)
		.getByRole('button', { name: /^Writer/ })
		.click();
	await requested;
	await expect(block(page).locator('a[href="/artists/2"]')).toHaveCount(0);
	await expect(block(page).locator('a[href="https://genius.com/stub-guest"]')).toBeVisible();
});

test('an opened list of roles is read by categories, each on its own line', async ({ page }) => {
	const roles = [
		{ role: 'Writer', artists: 1 },
		{ role: 'Artist', artists: 2 },
		{ role: 'Video Director', artists: 1 },
		{ role: 'Producer', artists: 1 },
		{ role: 'Featured', artists: 1 },
		{ role: 'Composer', artists: 1 },
		{ role: 'Vocals', artists: 1 },
		{ role: 'Mixing Engineer', artists: 1 },
		{ role: 'Artwork', artists: 1 },
		{ role: 'Mastering Engineer', artists: 1 },
		{ role: 'Guitar', artists: 1 },
		{ role: 'Label', artists: 1 }
	];
	await serve(page, roles);
	await page.goto('/artists/1');
	const filter = block(page).locator('[data-role-filter]');

	// Closed, the roles are one line: no labelled lines, and the rest waits behind "+N more".
	await expect(filter.locator('hr')).toHaveCount(0);
	await filter.getByRole('button', { name: '+2 more' }).click();

	// Opened, the roles are grouped: the credit flags without a line, then Production, Writing, Vocals, Instruments,
	// Audio, Visual, Business, and the Video work apart at the end; the empty groups are not shown, and each named
	// group has a line above it with its name.
	await expect(filter.locator('button[aria-pressed]')).toHaveText([
		'Artist 2',
		'Featured 1',
		'Producer 1',
		'Writer 1',
		'Composer 1',
		'Vocals 1',
		'Guitar 1',
		'Mixing Engineer 1',
		'Mastering Engineer 1',
		'Artwork 1',
		'Label 1',
		'Video Director 1'
	]);
	// Every group here fits one line, so none of them is shortened.
	await expect(filter.getByRole('button', { name: /^\+\d+ more$/ })).toHaveCount(0);
	await expect(filter.locator('[data-divider] span')).toHaveText([
		'Production',
		'Writing',
		'Vocals',
		'Instruments',
		'Audio',
		'Visual',
		'Business',
		'Video'
	]);
	await expect(filter.locator('hr')).toHaveCount(8);

	// A line is as long as the shorter of the group it names and the named group before it; the first named group
	// follows the credit flags, which have no line, so it has only its own width.
	const groups = await filter
		.locator('[data-group]')
		.evaluateAll((elements) => elements.map((element) => (element as HTMLElement).clientWidth));
	const named = groups.slice(1);
	const widths = named.map((width, i) => (i === 0 ? width : Math.min(width, named[i - 1])));
	await expect
		.poll(() =>
			filter
				.locator('[data-divider]')
				.evaluateAll((elements) => elements.map((element) => (element as HTMLElement).offsetWidth))
		)
		.toEqual(widths);
});

test('a group too long for two lines opens on its own', async ({ page }) => {
	const videos = Array.from({ length: 40 }, (_, i) => ({
		role: `Video Role ${String(i + 1).padStart(2, '0')}`,
		artists: 1
	}));
	await serve(page, [{ role: 'Artist', artists: 1 }, ...videos]);
	await page.goto('/artists/1');
	const filter = block(page).locator('[data-role-filter]');

	await filter.getByRole('button', { name: '+31 more' }).click(); // 41 roles: the first ten in the closed list

	// The group does not fit two lines: it keeps what fits and offers the rest on its own.
	const video = filter.locator('[data-group="Video"]');
	const more = video.getByRole('button', { name: /^\+\d+ more$/ });
	await expect(more).toBeVisible();
	expect(await video.locator('button[aria-pressed]:visible').count()).toBeLessThan(40);

	await more.click();
	await expect(video.locator('button[aria-pressed]:visible')).toHaveCount(40);
	await expect(video.getByRole('button', { name: 'less' })).toBeVisible();
});

test('the Members chip is offered even for an artist without members', async ({ page }) => {
	await serve(page, artist.collaboration_roles, []);
	await page.goto('/artists/1');
	await expect(block(page).getByRole('button', { name: 'Artist 2' })).toBeVisible();
	await expect(block(page).getByRole('button', { name: 'Members', exact: true })).toBeVisible();
});

test('the Members chip brings the members of the group back and keeps the choice in the chip', async ({
	page
}) => {
	await serve(page);
	await page.goto('/artists/1');
	const toggle = block(page).getByRole('button', { name: 'Members', exact: true });
	await expect(toggle).toHaveAttribute('aria-pressed', 'false');
	await expect(block(page).locator('a[href="/artists/3"]')).toHaveCount(0);
	const requested = page.waitForRequest((request) => {
		const url = new URL(request.url());
		return (
			url.pathname.endsWith('/artists/1/collaborators') &&
			url.searchParams.get('hide_members') === 'false'
		);
	});

	await toggle.click();
	await requested;
	await expect(toggle).toHaveAttribute('aria-pressed', 'true');
	await expect(block(page).locator('a[href="/artists/3"]')).toContainText('1 shared song · 2019');
	await expect(block(page).locator('a[href="/artists/2"]')).toBeVisible();
});
