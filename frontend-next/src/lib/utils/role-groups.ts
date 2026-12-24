// The roles of the credit filters, by the kind of work they describe, in the order the groups are read in. The groups
// are shown when the list of the roles is opened; a role that Genius adds later falls into Other instead of breaking
// the filter, and every Video role is taken by its prefix.
const GROUPS: { name: string; roles: readonly string[] }[] = [
	{ name: 'Credit', roles: ['Artist', 'Featured'] },
	{
		name: 'Production',
		roles: [
			'Producer',
			'Co-Producer',
			'Executive Producer',
			'Additional Production',
			'Vocal Producer',
			'Programmer',
			'Drum Programmer',
			'Loops',
			'Remixer',
			'DJ Mix'
		]
	},
	{ name: 'Writing', roles: ['Writer', 'Lyricist', 'Composer'] },
	{ name: 'Vocals', roles: ['Vocals', 'Additional Vocals', 'Background Vocals', 'Host'] },
	{
		name: 'Instruments',
		roles: [
			'Guitar',
			'Acoustic Guitar',
			'Electric Guitar',
			'Bass Guitar',
			'Acoustic Bass Guitar',
			'Drums',
			'Percussion',
			'Synthesizer',
			'Keyboards',
			'Piano',
			'Organ',
			'Violin',
			'Flute'
		]
	},
	{
		name: 'Audio',
		roles: [
			'Engineer',
			'Recording Engineer',
			'Mixing Engineer',
			'Mastering Engineer',
			'Vocal Engineer',
			'Additional Engineering',
			'Additional Vocal Engineering',
			'Additional Mixing',
			'Assistant Mixing Engineer'
		]
	},
	{
		name: 'Visual',
		roles: [
			'Artwork',
			'Additional Artwork',
			'Art Direction',
			'Art Concept',
			'Creative Director',
			'Graphic Design',
			'Photography',
			'Photography Editor',
			'Typography'
		]
	},
	{
		name: 'Business',
		roles: [
			'Label',
			'Copyright ©',
			'Phonographic Copyright ℗',
			'Distributor',
			'Publisher',
			'A&R',
			'Project Manager',
			'Manufacturer'
		]
	},
	{ name: 'Studio', roles: ['Mastered At', 'Mixed At'] },
	// The Video roles are taken by their prefix, so there is nothing to list here; they stand apart from the rest.
	{ name: 'Video', roles: [] }
];

const OTHER = 'Other';
const VIDEO = 'Video';

const PLACE = new Map<string, string>(
	GROUPS.flatMap(({ name, roles }) => roles.map((role): [string, string] => [role, name]))
);
const ORDER = new Map(
	[...GROUPS.map(({ name }) => name), OTHER].map((name, index) => [name, index])
);

/** The group of a role; a role the list does not know yet stands with the others. */
export function roleGroup(role: string) {
	return PLACE.get(role) ?? (role.startsWith(`${VIDEO} `) ? VIDEO : OTHER);
}

/** Where the group stands among the others. */
export function groupRank(group: string) {
	return ORDER.get(group) ?? ORDER.get(OTHER)!;
}

/** The roles by their group, the groups in the order they are read in; the roles keep the order they came in. */
export function groupRoles<T extends { role: string }>(roles: readonly T[]) {
	const byGroup = new Map<string, T[]>();
	for (const role of roles) {
		const group = roleGroup(role.role);
		const list = byGroup.get(group);
		if (list) list.push(role);
		else byGroup.set(group, [role]);
	}
	return [...byGroup].sort(([a], [b]) => groupRank(a) - groupRank(b));
}
