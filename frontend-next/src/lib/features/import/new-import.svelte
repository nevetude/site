<script lang="ts">
	import {
		api,
		type ArtistDetail,
		type ArtistHit,
		type ArtistType,
		type ImportCreate,
		type ImportMode
	} from '#lib/api/client.js';
	import ArtistTypeCycle from '#lib/components/artist-type-cycle.svelte';
	import ExtLink from '#lib/components/ext-link.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import GeniusArtistSearch from '#lib/features/import/genius-artist-search.svelte';
	import RosterEditor from '#lib/features/roster/roster-editor.svelte';

	const GROUP_ROUND: ArtistType[] = ['collective', 'group', 'label', 'person'];
	const EMPTY_ROUND: ArtistType[] = ['person', 'collective', 'group', 'label'];

	type Props = { onstart: (body: ImportCreate) => Promise<void> };
	type Selected = {
		hit: ArtistHit;
		detail: ArtistDetail | null;
		loading: boolean;
		error: string;
	};

	let { onstart }: Props = $props();

	const POLL_MS = 1000;
	const POLL_TRIES = 180; // three minutes: the root artist is read with its members
	// The mode and the type share one size: the standard 28px height and 60px, enough for "Collective".
	const CONTROL =
		'h-8 w-[60px] shrink-0 inline-flex items-center justify-center whitespace-nowrap rounded-md border border-transparent bg-muted px-0 py-0 text-sm font-medium text-foreground/70 transition-colors outline-none select-none hover:bg-foreground/15 hover:text-foreground focus-visible:border-focus disabled:opacity-50';

	let selected = $state<Selected | null>(null);
	let mode = $state<ImportMode>('full');
	let selectionKey = $state(0);
	let selectRun = 0;

	const detected = $derived((selected?.detail?.members.length ?? 0) > 0);
	const order = $derived(detected ? GROUP_ROUND : EMPTY_ROUND);
	const fallback = $derived(detected ? 'collective' : 'person');
	const modeName = $derived(mode === 'full' ? 'Full' : 'Base');
	const nextMode = $derived(mode === 'full' ? 'Base' : 'Full');
	const artistName = $derived(selected?.detail?.base_name ?? selected?.hit.name ?? '');
	// The search hit carries the page already, so the artist can be opened before it is read.
	const geniusUrl = $derived(selected?.detail?.genius_url ?? selected?.hit.url ?? null);

	async function detail(id: number) {
		const { data } = await api.GET('/api/v1/artists/{artist_id}', {
			params: { path: { artist_id: id } }
		});
		return data ?? null;
	}

	async function probe(hit: ArtistHit) {
		if (hit.artist_id) return await detail(hit.artist_id);
		const { data } = await api.GET('/api/v1/artists/search', {
			params: { query: { q: hit.name } }
		});
		const found = (data ?? []).find((one) => one.genius_id === hit.genius_id);
		return found ? await detail(found.id) : null;
	}

	async function findDetail(hit: ArtistHit, run: number, wait: boolean) {
		let known: ArtistDetail | null = null;
		try {
			known = await probe(hit);
		} catch {
			// the backend did not answer: the roster is not known yet
		}
		if (run !== selectRun) return null;
		for (let tryNo = 0; wait && known?.import_state !== 'full' && tryNo < POLL_TRIES; tryNo++) {
			await new Promise((resolve) => setTimeout(resolve, POLL_MS));
			if (run !== selectRun) return null;
			try {
				known = (await probe(hit)) ?? known;
			} catch {
				// a slow answer is not a failure: the next one may have it
			}
		}
		return known;
	}

	async function readArtist(hit: ArtistHit, run: number, wait: boolean) {
		const known = await findDetail(hit, run, wait);
		if (run !== selectRun) return;
		selected = { hit, detail: known, loading: false, error: '' };
		selectionKey += 1;
	}

	// The artist page alone, without the walk over its members and groups: enough for the name and the roster.
	// The backend reads it without an import job, so a click on the search hit is not an import. An artist already
	// read in full is not asked again.
	async function readShallow(hit: ArtistHit, run: number) {
		let known: ArtistDetail | null = null;
		try {
			known = await probe(hit);
		} catch {
			// the read below will say so
		}
		if (run !== selectRun) return;
		if (known?.import_state === 'full') {
			selected = { hit, detail: known, loading: false, error: '' };
			selectionKey += 1;
			return;
		}
		selected = { hit, detail: known, loading: true, error: '' };
		try {
			const { data } = await api.POST('/api/v1/artists/read', {
				body: { genius_id: hit.genius_id }
			});
			if (run !== selectRun) return;
			if (data) {
				selected = { hit, detail: data, loading: false, error: '' };
				selectionKey += 1;
				return;
			}
		} catch {
			if (run !== selectRun) return;
			selected = {
				hit,
				detail: known,
				loading: false,
				error: 'The artist was not read: the backend is not running.'
			};
			return;
		}
		if (run !== selectRun) return;
		selected = { hit, detail: known, loading: false, error: 'The artist was not read.' };
	}

	// Pressing a hit reads the artist page (the roster) and nothing more: the import starts with Import.
	function pick(hit: ArtistHit) {
		selectionKey += 1;
		const run = ++selectRun;
		selected = { hit, detail: null, loading: true, error: '' };
		void readShallow(hit, run);
	}

	async function startImport(): Promise<boolean> {
		const target = selected;
		if (!target || target.loading) return false;
		const run = ++selectRun;
		selected = { ...target, loading: true, error: '' };
		try {
			await onstart({
				kind: 'discography',
				genius_id: target.hit.genius_id,
				albums_limit: null,
				mode,
				group: null
			});
		} catch {
			if (run === selectRun) selected = { ...target, loading: false };
			return false;
		}
		void readArtist(target.hit, run, true);
		return true;
	}
</script>

<!-- One field: a press shows the previous searches, typing answers with artists live, and pressing an artist shows
     their roster below. The import starts with the Import button of the roster. The icon is a hint, not a button:
     there is nothing to submit. -->
<div class="flex flex-wrap items-center gap-3">
	<GeniusArtistSearch onpick={pick} />

	{#if selected}
		<div class="flex min-w-0 flex-1 flex-wrap items-center gap-3" aria-label="The found artist">
			<div class="flex min-w-0 flex-1 items-center gap-2">
				<Thumb
					src={selected.detail?.cover_url ?? selected.hit.image_url}
					name={artistName}
					class="size-9 rounded-md"
				/>
				<p class="min-w-0 flex-1 truncate text-sm font-medium">
					{#if geniusUrl}
						<ExtLink href={geniusUrl} class="hover:underline">{artistName}</ExtLink>
					{:else}
						{artistName}
					{/if}
				</p>
			</div>
			<div class="ml-auto flex shrink-0 items-center gap-2">
				<Button
					variant="ghost"
					class={CONTROL}
					title="Import: {modeName}. Press for {nextMode}."
					aria-label="Import: {modeName}. Press for {nextMode}."
					onclick={() => (mode = mode === 'full' ? 'base' : 'full')}
				>
					{modeName}
				</Button>
				{#if selected.detail}
					<ArtistTypeCycle artist={selected.detail} {order} {fallback} class={CONTROL} />
				{/if}
			</div>
		</div>
	{/if}
</div>

{#if selected}
	{#if selected.detail}
		{#if selected.error}<p class="text-sm text-destructive">{selected.error}</p>{/if}
		{#key selectionKey}
			<RosterEditor
				artist={selected.detail}
				members={selected.detail.members}
				busy={selected.loading}
				onimport={startImport}
			/>
		{/key}
	{:else}
		<section
			class="flex flex-wrap items-center gap-3 rounded-xl bg-card p-4"
			aria-label="The roster"
		>
			{#if selected.loading}
				<p class="min-w-0 flex-1 text-sm text-subtle">Reading the artist…</p>
			{:else if selected.error}
				<p class="min-w-0 flex-1 text-sm text-destructive">{selected.error}</p>
			{:else}
				<p class="min-w-0 flex-1 text-sm text-subtle">
					The roster appears when the artist has been read.
				</p>
			{/if}
			<Button onclick={startImport} disabled={selected.loading}>
				{#if selected.loading}<Spinner />{/if}
				Import
			</Button>
		</section>
	{/if}
{/if}
