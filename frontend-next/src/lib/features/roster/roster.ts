import type {
	ArtistRef,
	ArtistRole,
	MemberIn,
	MemberOut,
	ReleaseRef,
	RosterMemberOut
} from '#lib/api/client.js';
import { byPriority, DEFAULT_ROLE } from '#lib/features/artist/roles.js';
import { DATE_HINT } from '#lib/features/edit/patch.js';
import { isInvalidDate, parsePartialDate, writePartialDate } from '#lib/utils/partial-date.js';

/** The artist a name of the pasted text stands for, and where the text brought them from: Genius (`fromText`) or, a
 *  name Genius does not know, the library itself (`local`). Neither is set for an artist the table already had. */
export type RosterMatch = { artist: ArtistRef; fromText: boolean; local: boolean };

/** One row of the roster being edited, with the artist of the library it stands for. */
export type RosterRow = {
	key: number;
	name: string;
	start: string;
	end: string;
	hasLeft: boolean;
	roles: ArtistRole[];
	artist: ArtistRef;
	fromText: boolean;
	local: boolean;
	// The release a date follows and the field it filled when the row was read: a saved row keeps the release unless
	// its date was typed over.
	startRelease: ReleaseRef | null;
	startReleaseText: string;
	endRelease: ReleaseRef | null;
	endReleaseText: string;
};

export const normalized = (name: string) => name.trim().toLocaleLowerCase();

const rolesOf = (roles: ArtistRole[]): ArtistRole[] =>
	byPriority(roles.length ? roles : [DEFAULT_ROLE]);

/** The artist of the library whose name is exactly `name`, if there is one. */
export function exactMatch(found: ArtistRef[], name: string): ArtistRef | null {
	const wanted = normalized(name);
	return found.find((artist) => normalized(artist.base_name) === wanted) ?? null;
}

export function rowsFromRoster(
	members: RosterMemberOut[],
	matchOf: (name: string) => RosterMatch | null,
	nextKey: () => number
): RosterRow[] {
	return members.flatMap((member) => {
		const match = matchOf(member.name);
		if (!match) return [];
		const start = member.start ?? '';
		const end = member.end ?? '';
		return [
			{
				key: nextKey(),
				name: member.name,
				start,
				end,
				hasLeft: member.has_left,
				roles: rolesOf(member.roles),
				artist: match.artist,
				fromText: match.fromText,
				local: match.local,
				startRelease: null,
				startReleaseText: start,
				endRelease: null,
				endReleaseText: end
			}
		];
	});
}

export function rowsFromMembers(members: MemberOut[], nextKey: () => number): RosterRow[] {
	return members.map((member) => {
		const start = writePartialDate(member.starts_on, member.starts_precision);
		const end = writePartialDate(member.ends_on, member.ends_precision);
		return {
			key: nextKey(),
			name: member.artist.base_name,
			start,
			end,
			hasLeft: member.has_left,
			roles: rolesOf(member.roles),
			artist: member.artist,
			fromText: false,
			local: false,
			startRelease: member.start,
			startReleaseText: start,
			endRelease: member.end,
			endReleaseText: end
		};
	});
}

/** What stops the roster from being saved, or null. */
export function problem(rows: RosterRow[]): string | null {
	const seen = new Set<number>();
	for (const row of rows) {
		if (seen.has(row.artist.id)) return `${row.name} is in the roster twice.`;
		seen.add(row.artist.id);
		for (const date of [row.start, row.end]) {
			if (isInvalidDate(date)) return `${row.name}: a date is not valid, ${DATE_HINT}`;
		}
		if (row.start && row.end && row.start > row.end) {
			return `${row.name}: the start is after the end.`;
		}
	}
	return null;
}

const boundary = (
	text: string,
	release: ReleaseRef | null,
	releaseText: string
): MemberIn['start'] => {
	if (release && text === releaseText) {
		return release.kind === 'album' ? { album_id: release.id } : { song_id: release.id };
	}
	const date = parsePartialDate(text);
	return date ? { date: date.date, precision: date.precision } : null;
};

export function toMembers(rows: RosterRow[]): MemberIn[] {
	return rows.map((row) => ({
		member_id: row.artist.id,
		start: boundary(row.start, row.startRelease, row.startReleaseText),
		end: boundary(row.end, row.endRelease, row.endReleaseText),
		has_left: row.hasLeft,
		roles: byPriority(row.roles)
	}));
}
