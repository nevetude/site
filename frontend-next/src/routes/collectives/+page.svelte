<script lang="ts">
	import { api, type CollectiveCard, type FavoriteCard } from '#lib/api/client.js';
	import SectionHeader from '#lib/components/section-header.svelte';
	import SortableGrid from '#lib/components/sortable-grid.svelte';
	import CollectiveCardView from '#lib/features/collectives/collective-card.svelte';
	import FavoriteCardView from '#lib/features/lists/favorite-card.svelte';
	import { favorites } from '#lib/utils/favorites.svelte.js';
	import { session } from '#lib/utils/session.svelte.js';

	let collectives = $state<CollectiveCard[]>([]);
	let loading = $state(true);
	let failed = $state(false);

	async function load() {
		loading = true;
		failed = false;
		const { data, error } = await api.GET('/api/v1/collectives');
		if (error) failed = true;
		else collectives = data;
		loading = false;
	}

	async function reorderCollectives(next: CollectiveCard[]) {
		const previous = collectives;
		collectives = next;
		const { error } = await api.PUT('/api/v1/collectives/order', {
			body: next.map((card) => card.genius_id)
		});
		if (error) collectives = previous;
	}

	async function reorderFavorites(kind: FavoriteCard['kind'], next: FavoriteCard[]) {
		const previous = favorites.items;
		// `next` is one category only: the others stay as they were until the server sends the whole list again.
		favorites.items = [...next, ...previous.filter((card) => card.kind !== kind)];
		const { error } = await api.PUT('/api/v1/favorites/order', {
			body: { kind, ids: next.map((card) => card.genius_id) }
		});
		if (error) favorites.items = previous;
	}

	// A collective is already in its own list; a favorite of it does not make a second card in Groups.
	const collectiveIds = $derived(new Set(collectives.map((card) => card.genius_id)));
	const groups = $derived(
		favorites.items.filter((card) => card.kind === 'group' && !collectiveIds.has(card.genius_id))
	);
	const labels = $derived(favorites.items.filter((card) => card.kind === 'label'));
	const artists = $derived(
		favorites.items.filter((card) => card.kind === 'artist' && !collectiveIds.has(card.genius_id))
	);
	const total = $derived(collectives.length + groups.length + labels.length + artists.length);

	void load();
</script>

<section class="space-y-8">
	<SectionHeader title="Lists" count={loading ? undefined : total} />

	{#if failed}
		<p class="text-sm text-destructive">The lists did not load. Is the backend running?</p>
	{:else if !loading}
		<div class="space-y-3">
			<SectionHeader title="Collectives" count={collectives.length} />
			<SortableGrid
				items={collectives}
				key={(card) => card.genius_id}
				onreorder={reorderCollectives}
				disabled={!session.canEdit}
				empty="No collectives yet: press the type of an artist on the home page until it says Collective."
			>
				{#snippet children(card)}
					<CollectiveCardView {card} onchange={() => void load()} />
				{/snippet}
			</SortableGrid>
		</div>

		<div class="space-y-3">
			<SectionHeader title="Groups" count={groups.length} />
			<SortableGrid
				items={groups}
				key={(card) => card.genius_id}
				onreorder={(next) => reorderFavorites('group', next)}
				disabled={!session.canEdit}
				empty="No favorite groups yet: press the star on a group's card."
			>
				{#snippet children(card)}
					<FavoriteCardView {card} />
				{/snippet}
			</SortableGrid>
		</div>

		<div class="space-y-3">
			<SectionHeader title="Labels" count={labels.length} />
			<SortableGrid
				items={labels}
				key={(card) => card.genius_id}
				onreorder={(next) => reorderFavorites('label', next)}
				disabled={!session.canEdit}
				empty="No favorite labels yet: press the star on a label's card."
			>
				{#snippet children(card)}
					<FavoriteCardView {card} />
				{/snippet}
			</SortableGrid>
		</div>

		<div class="space-y-3">
			<SectionHeader title="Artists" count={artists.length} />
			<SortableGrid
				items={artists}
				key={(card) => card.genius_id}
				onreorder={(next) => reorderFavorites('artist', next)}
				disabled={!session.canEdit}
				empty="No favorite artists yet: press the star on an artist's card or page."
			>
				{#snippet children(card)}
					<FavoriteCardView {card} />
				{/snippet}
			</SortableGrid>
		</div>
	{/if}
</section>
