<script lang="ts">
	import History from '@lucide/svelte/icons/history';
	import Search from '@lucide/svelte/icons/search';
	import { api, type ArtistHit } from '#lib/api/client.js';
	import Thumb from '#lib/components/thumb.svelte';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Input } from '#lib/components/ui/input/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import { openPopover } from '#lib/utils/popover.js';

	// The import window searches Genius for an artist: the field answers live with the artists Genius knows, a press
	// shows the previous searches, and pressing a hit clears the field and calls `onpick`. The roster adds a member
	// with the same search. The first ten hits are shown at once; the rest follow a task later, so a long answer never
	// holds the first ones.
	let {
		label = 'Find an artist',
		placeholder = 'name',
		class: className = 'relative w-1/2 min-w-[16rem]',
		onpick
	}: {
		label?: string;
		placeholder?: string;
		class?: string;
		onpick: (hit: ArtistHit) => void;
	} = $props();

	const HISTORY_KEY = 'import-searches';
	const HISTORY_MAX = 10;
	const BATCH = 10;
	const dbLabel = { stub: 'Stub', full: 'In library' } as const;

	let query = $state('');
	let hits = $state<ArtistHit[] | null>(null);
	let history = $state<string[]>(readHistory());
	let searching = $state(false);
	let searchError = $state('');
	let open = $state(false);
	let anchor = $state<HTMLElement>();
	let list = $state<HTMLElement>();
	let searchRun = 0;

	function readHistory(): string[] {
		try {
			const stored: unknown = JSON.parse(localStorage.getItem(HISTORY_KEY) ?? '[]');
			return Array.isArray(stored)
				? stored.filter((s): s is string => typeof s === 'string').slice(0, HISTORY_MAX)
				: [];
		} catch {
			return []; // no storage (private mode) or a broken value: the history is a convenience, not a need
		}
	}

	function remember(text: string) {
		if (!text) return;
		history = [text, ...history.filter((s) => s !== text)].slice(0, HISTORY_MAX);
		try {
			localStorage.setItem(HISTORY_KEY, JSON.stringify(history));
		} catch {
			// the list still works for this visit
		}
	}

	async function search(text: string) {
		const run = ++searchRun;
		searching = true;
		searchError = '';
		try {
			const { data } = await api.GET('/api/v1/genius/search/artists', {
				params: { query: { q: text } }
			});
			if (run !== searchRun || query.trim() !== text) return;
			if (!data) {
				hits = null;
				searchError = 'The search failed: Genius did not answer';
				return;
			}
			hits = data.slice(0, BATCH);
			searching = false;
			for (let end = BATCH; end < data.length; end += BATCH) {
				await new Promise((resolve) => setTimeout(resolve, 0));
				if (run !== searchRun || query.trim() !== text) return;
				hits = data.slice(0, end + BATCH);
			}
		} catch {
			if (run !== searchRun || query.trim() !== text) return;
			searchError = 'The search failed: the backend is not running';
		} finally {
			if (run === searchRun) searching = false;
		}
	}

	// A moment after the last key, so typing does not ask Genius for every prefix of the name.
	$effect(() => {
		const text = query.trim();
		searchRun += 1; // an answer to an older text is not shown
		hits = null;
		if (!text) {
			searching = false;
			return;
		}
		searching = true;
		const timer = setTimeout(() => void search(text), 300);
		return () => clearTimeout(timer);
	});

	$effect(() => {
		if (!open || !list || !anchor) return;
		return openPopover(list, anchor, () => (open = false));
	});

	function show() {
		history = readHistory();
		open = true;
	}

	function pick(hit: ArtistHit) {
		remember(query.trim());
		open = false;
		query = '';
		hits = null;
		searching = false;
		onpick(hit);
	}
</script>

<div bind:this={anchor} class={className}>
	<Input
		bind:value={query}
		onfocus={show}
		onclick={show}
		aria-label={label}
		{placeholder}
		class="pr-9"
	/>
	<span class="pointer-events-none absolute inset-y-0 right-3 flex items-center text-subtle">
		{#if searching}<Spinner class="size-4" />{:else}<Search class="size-4" />{/if}
	</span>
</div>

<ul
	bind:this={list}
	popover="manual"
	aria-label={query.trim() ? 'Found' : 'Previous searches'}
	class="popup max-h-[min(32rem,calc(100vh_-_1rem))]"
>
	{#if query.trim()}
		{#if searching}
			<li class="p-4 text-center text-sm text-muted-foreground">Searching…</li>
		{:else if searchError}
			<li class="p-4 text-center text-sm text-destructive">{searchError}</li>
		{:else}
			{#each hits ?? [] as hit (hit.genius_id)}
				<li>
					<Button
						variant="ghost"
						class="h-auto w-full justify-start gap-3 px-3 py-2 font-normal"
						onclick={() => pick(hit)}
					>
						<Thumb src={hit.image_url} name={hit.name} class="size-8 rounded-full" />
						<span class="min-w-0 flex-1 truncate text-left">{hit.name}</span>
						{#if hit.db_state}<Badge variant="success">{dbLabel[hit.db_state]}</Badge>{/if}
					</Button>
				</li>
			{:else}
				<li class="p-4 text-center text-sm text-muted-foreground">Nothing found</li>
			{/each}
		{/if}
	{:else}
		{#each history as text (text)}
			<li>
				<Button
					variant="ghost"
					class="h-auto w-full justify-start gap-3 px-3 py-2 font-normal"
					onclick={() => (query = text)}
				>
					<History class="size-4 shrink-0 text-subtle" aria-hidden="true" />
					<span class="min-w-0 flex-1 truncate text-left">{text}</span>
				</Button>
			</li>
		{:else}
			<li class="p-4 text-center text-sm text-muted-foreground">No previous searches</li>
		{/each}
	{/if}
</ul>
