<script lang="ts">
	import { untrack } from 'svelte';
	import X from '@lucide/svelte/icons/x';
	import { api, type ArtistHit, type ArtistRef, type MemberOut } from '#lib/api/client.js';
	import ExtLink from '#lib/components/ext-link.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { Button } from '#lib/components/ui/button/index.js';
	import { Checkbox } from '#lib/components/ui/checkbox/index.js';
	import { Spinner } from '#lib/components/ui/spinner/index.js';
	import * as Table from '#lib/components/ui/table/index.js';
	import { Textarea } from '#lib/components/ui/textarea/index.js';
	import MemberRoles from '#lib/features/artist/member-roles.svelte';
	import { DEFAULT_ROLE } from '#lib/features/artist/roles.js';
	import GeniusArtistSearch from '#lib/features/import/genius-artist-search.svelte';
	import PartialDateInput from '#lib/features/edit/partial-date-input.svelte';
	import ArtistHover from '#lib/features/roster/artist-hover.svelte';
	import {
		exactMatch,
		normalized,
		problem,
		rowsFromMembers,
		rowsFromRoster,
		toMembers,
		type RosterMatch,
		type RosterRow
	} from '#lib/features/roster/roster.js';
	import { apiError } from '#lib/utils/api-error.js';

	let {
		artist,
		members,
		busy = false,
		onimport
	}: {
		artist: ArtistRef;
		members: MemberOut[];
		busy?: boolean;
		onimport: () => Promise<boolean>;
	} = $props();

	let nextKey = 0;
	let rows = $state<RosterRow[]>(untrack(() => rowsFromMembers(members, () => nextKey++)));
	let text = $state('');
	let reading = $state(false);
	let importing = $state(false);
	let error = $state('');
	let warning = $state('');
	let message = $state('');

	function add(artist: ArtistRef) {
		if (rows.some((row) => row.artist.id === artist.id)) {
			error = `${artist.base_name} is in the roster already.`;
			return;
		}
		error = '';
		warning = '';
		message = '';
		rows = [
			...rows,
			{
				key: nextKey++,
				name: artist.base_name,
				start: '',
				end: '',
				hasLeft: false,
				roles: [DEFAULT_ROLE],
				artist,
				fromText: false,
				local: false,
				startRelease: null,
				startReleaseText: '',
				endRelease: null,
				endReleaseText: ''
			}
		];
	}

	async function addHit(hit: ArtistHit) {
		error = '';
		warning = '';
		message = '';
		try {
			const { data, error: refused } = await api.POST('/api/v1/artists/resolve', {
				body: {
					name: hit.name,
					create: false,
					genius_id: hit.genius_id,
					image_url: hit.image_url,
					url: hit.url
				}
			});
			if (refused || !data) {
				error = refused ? apiError(refused) : 'The artist was not added.';
				return;
			}
			add(data);
		} catch {
			error = 'The artist was not added: the backend is not running.';
		}
	}

	async function readList() {
		const value = text.trim();
		if (!value) return;
		error = '';
		warning = '';
		message = '';
		reading = true;
		try {
			const { data, error: refused } = await api.POST('/api/v1/roster/parse', {
				body: { text: value }
			});
			if (refused || !data) {
				error = refused ? apiError(refused) : 'The list was not read.';
				return;
			}
			// The rows already in the table stay theirs: a member the text names again is not a member the text brought.
			const known = new Set(rows.map((row) => row.artist.id));
			const byName = new Map(
				rows.flatMap((row) => [
					[normalized(row.name), row.artist] as const,
					[normalized(row.artist.base_name), row.artist] as const
				])
			);
			const found = await Promise.all(
				data.map(async (member): Promise<RosterMatch | null> => {
					for (const name of [member.name, ...member.aliases]) {
						const existing = byName.get(normalized(name));
						if (existing) return { artist: existing, fromText: false, local: false };
						const { data: hits } = await api.GET('/api/v1/artists/search', {
							params: { query: { q: name } }
						});
						const artist = exactMatch(hits ?? [], name);
						if (artist) return { artist, fromText: false, local: false };
					}
					const { data: artist } = await api.POST('/api/v1/artists/resolve', {
						body: { name: member.name, create: true }
					});
					if (!artist) return null;
					if (known.has(artist.id)) return { artist, fromText: false, local: false };
					return artist.genius_id === null
						? { artist, fromText: false, local: true }
						: { artist, fromText: true, local: false };
				})
			);
			const missing = data.filter((_, index) => !found[index]).map((member) => member.name);
			const local = found.flatMap((match) => (match?.local ? [match.artist.base_name] : []));
			const matches = new Map(
				data.flatMap((member, index) => {
					const match = found[index];
					if (!match) return [];
					return [member.name, ...member.aliases].map((name) => [normalized(name), match] as const);
				})
			);
			rows = rowsFromRoster(
				data,
				(name) => matches.get(normalized(name)) ?? null,
				() => nextKey++
			);
			if (missing.length) {
				error = `Not added: ${missing.join(', ')}.`;
			}
			if (local.length) {
				warning = `Genius does not know ${local.join(', ')}: kept by hand, fill them in later.`;
			}
		} catch {
			error = 'The list was not read: the backend is not running.';
		} finally {
			reading = false;
		}
	}

	async function submit() {
		const bad = problem(rows);
		if (bad) {
			error = bad;
			return;
		}
		if (rows.some((row) => row.artist.id === artist.id)) {
			error = `${artist.base_name} cannot be a member of itself.`;
			return;
		}
		error = '';
		warning = '';
		message = '';
		importing = true;
		try {
			if (artist.import_state === 'full' || rows.length > 0) {
				const { error: refused } = await api.PUT('/api/v1/artists/{group_id}/members', {
					params: { path: { group_id: artist.id } },
					body: toMembers(rows)
				});
				if (refused) {
					error = apiError(refused);
					return;
				}
			}
			if (!(await onimport())) {
				error = 'The import was not started.';
				return;
			}
			message = `The import of ${artist.base_name} started.`;
		} catch {
			error = 'The import was not started.';
		} finally {
			importing = false;
		}
	}
</script>

<section class="space-y-3" aria-label="The roster">
	<div class="overflow-x-auto rounded-xl bg-card">
		<Table.Root class="min-w-[38rem] table-fixed">
			<colgroup>
				<col class="w-[30%]" />
				<col class="w-[30%]" />
				<col class="w-52" />
				<col class="w-10" />
			</colgroup>
			<Table.Header class="border-b border-border">
				<Table.Row class="hover:bg-transparent">
					<Table.Head class="pl-3 text-[11px] font-medium tracking-wide text-subtle uppercase"
						>Member</Table.Head
					>
					<Table.Head class="text-[11px] font-medium tracking-wide text-subtle uppercase"
						>Roles</Table.Head
					>
					<Table.Head class="text-[11px] font-medium tracking-wide text-subtle uppercase"
						>Years</Table.Head
					>
					<Table.Head class="pr-3 text-right"><span class="sr-only">Take out</span></Table.Head>
				</Table.Row>
			</Table.Header>
			<Table.Body>
				{#each rows as row (row.key)}
					<Table.Row class="border-b border-border/60 last:border-0">
						<Table.Cell class="py-2 pl-3 whitespace-normal">
							<div class="flex min-w-0 items-center gap-2">
								<ArtistHover artist={row.artist} class="min-w-0">
									<Thumb
										src={row.artist.cover_url}
										name={row.artist.base_name}
										class="size-8 rounded-md"
									/>
									<span class="min-w-0 truncate text-[13px] font-medium">
										{#if row.artist.genius_url}
											<ExtLink href={row.artist.genius_url} class="hover:underline"
												>{row.artist.base_name}</ExtLink
											>
										{:else}
											<span>{row.artist.base_name}</span>
										{/if}
									</span>
								</ArtistHover>
								{#if row.fromText || row.local}
									<Badge
										variant="warning"
										class="shrink-0"
										title={row.local
											? 'Genius has no artist for this name: kept by hand'
											: `Found on Genius from the pasted text: ${row.name}`}
									>
										{row.local ? 'Not on Genius' : 'From text'}
									</Badge>
								{/if}
							</div>
						</Table.Cell>
						<Table.Cell class="py-2 align-top">
							<MemberRoles bind:roles={row.roles} name={row.name} />
						</Table.Cell>
						<Table.Cell class="py-2 align-top">
							<div class="flex flex-wrap items-center gap-1">
								<PartialDateInput
									bind:value={row.start}
									label="The year {row.name} joined"
									placeholder="from"
									class="h-7 w-[4.5rem]"
								/>
								<span class="text-xs text-subtle" aria-hidden="true">–</span>
								<PartialDateInput
									bind:value={row.end}
									label="The year {row.name} left"
									placeholder="to"
									class="h-7 w-[4.5rem]"
								/>
								<label
									class="flex items-center gap-1 text-[11px] text-subtle"
									title="Left the group, when is not known"
								>
									<Checkbox bind:checked={row.hasLeft} aria-label="{row.name} has left" />
									left
								</label>
							</div>
						</Table.Cell>
						<Table.Cell class="py-2 pr-3 align-top">
							<Button
								variant="close"
								size="icon"
								class="size-6"
								aria-label="Take {row.name} out of the roster"
								onclick={() => {
									message = '';
									rows = rows.filter((one) => one !== row);
								}}
							>
								<X class="size-3" />
							</Button>
						</Table.Cell>
					</Table.Row>
				{:else}
					<Table.Row class="hover:bg-transparent">
						<Table.Cell colspan={4} class="py-6 text-center text-sm text-muted-foreground">
							No members yet.
						</Table.Cell>
					</Table.Row>
				{/each}
			</Table.Body>
		</Table.Root>
	</div>

	<div class="space-y-2">
		<Textarea
			bind:value={text}
			rows={1}
			aria-label="The roster as text"
			class="min-h-8 resize-none overflow-hidden font-mono text-xs"
		/>
		<Button
			variant="ghost"
			class="h-7 px-2 text-xs"
			onclick={readList}
			disabled={reading || !text.trim()}
		>
			{#if reading}<Spinner />{/if}
			Read the list
		</Button>
	</div>

	<div class="flex flex-wrap items-center gap-3">
		<GeniusArtistSearch label="Add a member" placeholder="add a member" onpick={addHit} />
		<Button class="ml-auto" onclick={submit} disabled={importing || busy}>
			{#if importing || busy}<Spinner />{/if}
			Import
		</Button>
	</div>
	{#if error}<p class="text-sm text-destructive">{error}</p>{/if}
	{#if warning}<p class="text-sm text-warning">{warning}</p>{/if}
	{#if message}<p class="text-sm text-success">{message}</p>{/if}
</section>
