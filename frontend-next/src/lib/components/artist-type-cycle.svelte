<script lang="ts">
	import { untrack } from 'svelte';
	import { api, type ArtistType } from '#lib/api/client.js';
	import { cn } from '#lib/utils/cn.js';

	// The type of an artist on a card, changed in place, and round again. A type outside the round (none, "other")
	// starts it at the first one. The card shows the type it has; the one press sets the next. The lists are not read
	// again, so the card stays where it is until the page is reloaded.
	const ROUND: ArtistType[] = ['collective', 'label', 'group', 'person'];
	const NAMES: Record<string, string> = {
		collective: 'Collective',
		label: 'Label',
		group: 'Group',
		person: 'Person',
		other: 'Other'
	};

	let {
		artist,
		order = ROUND,
		fallback = null,
		class: className = ''
	}: {
		artist: { id: number; artist_type: ArtistType | null };
		order?: ArtistType[];
		fallback?: ArtistType | null;
		class?: string;
	} = $props();

	let type = $state<ArtistType | null>(untrack(() => artist.artist_type ?? fallback));
	let saving = $state(false);
	const current = $derived(type ? NAMES[type] : 'No type');
	const next = $derived(order[(order.indexOf(type ?? 'other') + 1) % order.length] ?? order[0]);

	async function cycle() {
		saving = true;
		const { error } = await api.PATCH('/api/v1/artists/{artist_id}', {
			params: { path: { artist_id: artist.id } },
			body: { artist_type: next }
		});
		saving = false;
		if (!error) type = next;
	}
</script>

<button
	type="button"
	class={cn(
		'relative shrink-0 rounded-md bg-muted px-2 py-0.5 text-xs text-foreground/70 hover:bg-foreground/15 hover:text-foreground disabled:opacity-50',
		className
	)}
	title="Type: {current}. Press for {NAMES[next]}."
	aria-label="Type: {current}. Press for {NAMES[next]}."
	disabled={saving}
	onclick={(event) => {
		event.stopPropagation();
		void cycle();
	}}
>
	{current}
</button>
