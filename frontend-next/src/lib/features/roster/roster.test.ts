import { describe, expect, it } from 'vitest';
import type { ArtistRef, MemberOut, ReleaseRef, RosterMemberOut } from '#lib/api/client.js';
import {
	exactMatch,
	problem,
	rowsFromMembers,
	rowsFromRoster,
	toMembers,
	type RosterRow
} from '#lib/features/roster/roster.js';

const artist = (id: number, name: string): ArtistRef => ({
	id,
	genius_id: id * 10,
	base_name: name,
	cover_url: null,
	genius_url: null,
	artist_type: null,
	import_state: 'full'
});

const release = (kind: 'album' | 'song', id: number): ReleaseRef => ({
	kind,
	id,
	name: 'A release',
	variant: null,
	release_date: '2017-05-02',
	release_date_precision: 'day'
});

const member = (patch: Partial<MemberOut> = {}): MemberOut => ({
	artist: artist(1, 'Hi-C'),
	starts_on: '2017-05-02',
	starts_precision: 'day',
	ends_on: null,
	ends_precision: null,
	has_left: false,
	start: release('album', 5),
	end: null,
	roles: ['vocals'],
	...patch
});

const match = (artists: ArtistRef[], name: string, fromText = false) => {
	const artist = exactMatch(artists, name);
	return artist ? { artist, fromText, local: false } : null;
};

const row = (patch: Partial<RosterRow> = {}): RosterRow => ({
	key: 0,
	name: 'Hi-C',
	start: '2017',
	end: '2021',
	hasLeft: true,
	roles: ['vocals'],
	artist: artist(1, 'Hi-C'),
	fromText: false,
	local: false,
	startRelease: null,
	startReleaseText: '2017',
	endRelease: null,
	endReleaseText: '2021',
	...patch
});

const parsed = (patch: Partial<RosterMemberOut> = {}): RosterMemberOut => ({
	name: 'Hi-C',
	aliases: [],
	roles: ['vocals'],
	unknown_roles: [],
	start: '2017',
	end: '2021',
	active: false,
	has_left: false,
	years: '2017–2021',
	...patch
});

describe('rowsFromRoster', () => {
	it('finds the artist by an exact name and keeps the parsed roles and years', () => {
		let key = 0;
		const hi = artist(1, 'Hi-C');
		const [row] = rowsFromRoster(
			[parsed({ roles: ['producer', 'vocals'] })],
			(name) => match([hi], name),
			() => key++
		);
		expect(row).toMatchObject({
			name: 'Hi-C',
			start: '2017',
			end: '2021',
			hasLeft: false,
			roles: ['producer', 'vocals'],
			artist: hi,
			fromText: false,
			startRelease: null,
			endRelease: null
		});
	});

	it('marks a member the text brought to the table', () => {
		const board = artist(2, 'A$AP P On The Boards');
		const [row] = rowsFromRoster(
			[parsed({ name: 'P on the Boards' })],
			() => ({ artist: board, fromText: true, local: false }),
			() => 0
		);
		expect(row).toMatchObject({ artist: board, fromText: true });
	});

	it('marks a name kept by hand as not on Genius', () => {
		const local = { ...artist(3, 'A$AP AV'), genius_id: null };
		const [row] = rowsFromRoster(
			[parsed({ name: 'A$AP AV' })],
			() => ({ artist: local, fromText: false, local: true }),
			() => 0
		);
		expect(row).toMatchObject({ artist: local, fromText: false, local: true });
	});

	it('leaves out a name the library does not have', () => {
		const rows = rowsFromRoster(
			[parsed(), parsed({ name: 'Unknown' })],
			(name) => match([artist(1, 'Hi-C')], name),
			() => 0
		);
		expect(rows.map((one) => one.name)).toEqual(['Hi-C']);
	});

	it('gives a member without roles the role Artist', () => {
		const [row] = rowsFromRoster(
			[parsed({ roles: [] })],
			(name) => match([artist(1, 'Hi-C')], name),
			() => 0
		);
		expect(row.roles).toEqual(['artist']);
	});
});

describe('rowsFromMembers', () => {
	it('writes the dates the way they are typed, with the release each follows', () => {
		let key = 0;
		const [start, end] = rowsFromMembers(
			[
				member(),
				member({
					artist: artist(2, 'Krxxk'),
					starts_on: null,
					starts_precision: null,
					start: null,
					ends_on: '2021-01-01',
					ends_precision: 'year',
					end: release('song', 7),
					has_left: true,
					roles: ['design']
				})
			],
			() => key++
		);
		expect([start.key, end.key]).toEqual([0, 1]);
		expect(start).toMatchObject({
			name: 'Hi-C',
			start: '2017-05-02',
			end: '',
			hasLeft: false,
			fromText: false,
			startRelease: release('album', 5),
			startReleaseText: '2017-05-02',
			endRelease: null
		});
		expect(end).toMatchObject({
			name: 'Krxxk',
			start: '',
			end: '2021',
			hasLeft: true,
			startRelease: null,
			endRelease: release('song', 7),
			endReleaseText: '2021'
		});
	});

	it('shows the roles once, in the order of the page', () => {
		const [one] = rowsFromMembers([member({ roles: ['vocals', 'producer', 'vocals'] })], () => 0);
		expect(one.roles).toEqual(['producer', 'vocals']);
	});

	it('gives a member without roles the role Artist', () => {
		const [one] = rowsFromMembers([member({ roles: [] })], () => 0);
		expect(one.roles).toEqual(['artist']);
	});
});

describe('problem', () => {
	it('wants each artist once', () => {
		expect(problem([])).toBeNull();
		expect(problem([row(), row({ key: 1 })])).toMatch(/twice/);
		expect(problem([row(), row({ key: 1, name: 'Krxxk', artist: artist(2, 'Krxxk') })])).toBeNull();
	});

	it('checks the dates', () => {
		expect(problem([row({ start: '2017-13' })])).toMatch(/not valid/);
		expect(problem([row({ start: '2019', end: '2017' })])).toMatch(/start is after the end/);
	});
});

describe('toMembers', () => {
	it('keeps the release of a date that was not typed over', () => {
		const [one] = toMembers([
			row({
				start: '2017-05-02',
				startRelease: release('album', 5),
				startReleaseText: '2017-05-02',
				end: '2021',
				endRelease: release('song', 7),
				endReleaseText: '2021',
				hasLeft: true,
				roles: ['vocals', 'producer', 'vocals']
			})
		]);
		expect(one).toEqual({
			member_id: 1,
			start: { album_id: 5 },
			end: { song_id: 7 },
			has_left: true,
			roles: ['producer', 'vocals']
		});
	});

	it('sends a typed date as a date, and an empty field as none', () => {
		const [one] = toMembers([
			row({
				start: '2018-05',
				startRelease: release('album', 5),
				startReleaseText: '2017-05-02',
				end: ''
			})
		]);
		expect([one.start, one.end]).toEqual([{ date: '2018-05-01', precision: 'month' }, null]);
	});
});
