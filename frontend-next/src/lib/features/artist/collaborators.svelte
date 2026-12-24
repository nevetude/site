<script lang="ts">
	import { resolve } from '$app/paths';
	import { snapshot } from '$app/navigation';
	import { untrack } from 'svelte';
	import { api, type CollaboratorOut, type CollaboratorRoleCount } from '#lib/api/client.js';
	import ExtLink from '#lib/components/ext-link.svelte';
	import ListSection from '#lib/components/list-section.svelte';
	import RoleFilter, { chip } from '#lib/components/role-filter.svelte';
	import SectionHeader from '#lib/components/section-header.svelte';
	import SortMenu from '#lib/components/sort-menu.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { PagedList } from '#lib/utils/paged.svelte.js';
	import { BY_NAME, BY_RELEASED, type Order } from '#lib/utils/sort.js';

	// The artists who share songs with this one: a guest here and a host there count alike. A role filter wants all the
	// chosen roles; the artists of the same group are left out, as the members block or the group itself shows them
	// already, unless the `Members` chip asks for them.
	let { artistId, roles }: { artistId: number; roles: CollaboratorRoleCount[] } = $props();

	const PAGE = 60;
	const BY_SHARED = { value: 'shared', label: 'Shared', first: 'desc' } as const;
	const SORTS = [BY_SHARED, BY_NAME, BY_RELEASED];

	let sort = $state<(typeof SORTS)[number]['value']>('shared');
	let order = $state<Order | null>(null);
	let selected = $state<string[]>([]);
	let showMembers = $state(false);

	const list = new PagedList<CollaboratorOut>(async (offset) => {
		const { data } = await api.GET('/api/v1/artists/{artist_id}/collaborators', {
			params: {
				path: { artist_id: artistId },
				query: {
					roles: selected,
					hide_members: !showMembers,
					sort,
					order: order ?? undefined,
					limit: PAGE,
					offset
				}
			}
		});
		return data;
	});

	const snapshotId = untrack(() => `artist:${artistId}:collaborators`);
	const queryKey = () => JSON.stringify([artistId, sort, order, selected, showMembers]);
	let lastQuery = '';

	snapshot({
		id: snapshotId,
		capture: () => ({
			sort,
			order,
			selected,
			showMembers,
			query: queryKey(),
			list: list.capture()
		}),
		restore: (saved) => {
			sort = saved.sort;
			order = saved.order;
			selected = saved.selected;
			showMembers = saved.showMembers;
			if (!saved.list.loading) {
				lastQuery = saved.query;
				list.restore(saved.list);
			}
		}
	});

	$effect(() => {
		const query = queryKey();
		if (query === lastQuery) return;
		lastQuery = query;
		void list.reload();
	});

	// The flags start with the roles of the credit line, then the rest as the API counts them.
	const FLAGS = ['Artist', 'Featured', 'Producer'];
	const flagRank = (role: string) => (FLAGS.includes(role) ? FLAGS.indexOf(role) : FLAGS.length);
	const chips = $derived(
		[...roles]
			.sort((a, b) => flagRank(a.role) - flagRank(b.role))
			.map(({ role, artists }) => ({ role, count: artists }))
	);

	// The credit line first, then the credit roles by name: the same order on every card.
	const rank = (role: string) => (role === 'Artist' ? 0 : role === 'Featured' ? 1 : 2);
	const rolesOf = (list: string[]) =>
		[...list].sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
	const meta = (row: CollaboratorOut) =>
		`${row.songs} shared ${row.songs === 1 ? 'song' : 'songs'}${row.latest ? ` · ${row.latest.slice(0, 4)}` : ''}`;
</script>

{#if list.total > 0}
	<section class="space-y-3">
		<SectionHeader title="Collaborations" count={list.total}>
			{#snippet actions()}
				<div class="flex items-center gap-2">
					<button
						type="button"
						aria-pressed={showMembers}
						class={chip(showMembers)}
						onclick={() => (showMembers = !showMembers)}
					>
						Members
					</button>
					<SortMenu options={SORTS} bind:sort bind:order />
				</div>
			{/snippet}
		</SectionHeader>

		<RoleFilter roles={chips} bind:selected snapshotId={`${snapshotId}:roles`} />

		<ListSection {list} failed="The collaborators did not load." empty="No collaborators">
			<div class="grid grid-cols-[repeat(auto-fill,minmax(12.25rem,1fr))] gap-3">
				{#each list.items as row (row.artist.id)}
					{@const ext = row.artist.import_state === 'stub' ? row.artist.genius_url : null}
					{@const own = resolve('/artists/[id]', { id: String(row.artist.id) })}
					<svelte:element
						this={ext ? 'div' : 'a'}
						href={ext ? undefined : own}
						class="flex items-center gap-3 rounded-xl bg-card p-2.5 hover:bg-muted/60{ext
							? ' relative'
							: ''}"
					>
						{#if ext}
							<a href={own} aria-label={row.artist.base_name} class="absolute inset-0 z-10"></a>
						{/if}
						<Thumb
							src={row.artist.cover_url}
							name={row.artist.base_name}
							class="size-10 rounded-lg"
						/>
						<span class="min-w-0 flex-1">
							{#if ext}
								<ExtLink href={ext} class="relative z-20 block truncate text-sm text-foreground">
									{row.artist.base_name}
								</ExtLink>
							{:else}
								<span class="block truncate text-sm text-foreground">{row.artist.base_name}</span>
							{/if}
							<span class="block truncate text-xs text-foreground/70">
								{rolesOf(row.roles).join(' · ')}
							</span>
							<span class="block truncate text-xs text-subtle tabular-nums">
								{meta(row)}
							</span>
						</span>
						{#if row.artist.import_state === 'stub'}<Badge>Stub</Badge>{/if}
					</svelte:element>
				{/each}
			</div>
		</ListSection>
	</section>
{/if}
