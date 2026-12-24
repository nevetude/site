<script lang="ts">
	import { untrack } from 'svelte';
	import { api, type ArtistCard as ArtistCardData, type RoleCount } from '#lib/api/client.js';
	import ListSection from '#lib/components/list-section.svelte';
	import RoleFilter from '#lib/components/role-filter.svelte';
	import SectionHeader from '#lib/components/section-header.svelte';
	import SortMenu from '#lib/components/sort-menu.svelte';
	import ArtistCard from '#lib/features/home/artist-card.svelte';
	import { SORTS, type Block, type SortField } from '#lib/features/home/artists.js';
	import { PagedList } from '#lib/utils/paged.svelte.js';
	import type { Order } from '#lib/utils/sort.js';

	let { block, q = '' }: { block: Block; q?: string } = $props();

	const PAGE = 60;

	let sort = $state<SortField>('tracks');
	let order = $state<Order | null>(null);
	let selected = $state<string[]>([]);
	let roles = $state<RoleCount[]>([]);

	const list = new PagedList<ArtistCardData>(async (offset) => {
		const { data } = await api.GET('/api/v1/artists', {
			params: {
				query: {
					...block.filters,
					q: q || undefined,
					roles: selected,
					sort,
					order: order ?? undefined,
					limit: PAGE,
					offset
				}
			}
		});
		return data;
	});

	// A new sort, a new set of roles or another search starts the list again from the top.
	$effect(() => {
		void [sort, order, selected, q];
		// The reload reads the total it starts from: untracked, the effect does not run again when the answer sets it.
		untrack(() => list.reload());
	});

	$effect(() => {
		void api
			.GET('/api/v1/artists/roles', {
				params: { query: { ...block.filters, q: q || undefined } }
			})
			.then(({ data }) => (roles = data ?? []));
	});
</script>

{#if !q || list.total > 0}
	<section class="space-y-3">
		<SectionHeader title={block.title} count={block.count === false ? undefined : list.total}>
			{#snippet actions()}<SortMenu options={SORTS} bind:sort bind:order />{/snippet}
		</SectionHeader>

		<RoleFilter
			roles={roles.map(({ role, artists }) => ({ role, count: artists }))}
			bind:selected
		/>

		<ListSection {list} failed="The list did not load. Is the backend running?" empty="No artists">
			<div class="grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fill,minmax(14.875rem,1fr))]">
				{#each list.items as artist (artist.id)}
					<ArtistCard {artist} />
				{/each}
			</div>
		</ListSection>
	</section>
{/if}
