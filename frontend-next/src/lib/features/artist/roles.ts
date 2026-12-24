import type { ArtistRole } from '#lib/api/client.js';

/** The roles of a member, in the order they are shown: the wider roles first, then the instruments by how much they
 *  define the sound of a group (the same order as the enum of the API). */
export const ROLES: { value: ArtistRole; label: string }[] = [
	{ value: 'founder', label: 'Founder' },
	{ value: 'artist', label: 'Artist' },
	{ value: 'producer', label: 'Producer' },
	{ value: 'artwork', label: 'Artwork' },
	{ value: 'design', label: 'Design' },
	{ value: 'vocals', label: 'Vocals' },
	{ value: 'guitar', label: 'Guitar' },
	{ value: 'bass', label: 'Bass' },
	{ value: 'drums', label: 'Drums' },
	{ value: 'keyboards', label: 'Keyboards' },
	{ value: 'synthesizer', label: 'Synthesizer' },
	{ value: 'percussion', label: 'Percussion' },
	{ value: 'strings', label: 'Strings' },
	{ value: 'brass', label: 'Brass' },
	{ value: 'woodwind', label: 'Woodwind' },
	{ value: 'other', label: 'Other' }
];

/** The role of an artist who is added to a group: Artist, until the user says another one. */
export const DEFAULT_ROLE: ArtistRole = 'artist';

const ORDER = new Map(ROLES.map(({ value }, index) => [value, index]));

/** The roles each once, in the order of `ROLES`. */
export function byPriority(roles: readonly ArtistRole[]) {
	return [...new Set(roles)].sort(
		(a, b) => (ORDER.get(a) ?? ROLES.length) - (ORDER.get(b) ?? ROLES.length)
	);
}

export const roleLabel = (role: ArtistRole) =>
	ROLES.find((one) => one.value === role)?.label ?? role;
