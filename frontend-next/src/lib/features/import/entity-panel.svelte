<script lang="ts">
	import type { ImportKind, RequestRow } from '#lib/api/client.js';
	import ExtLink from '#lib/components/ext-link.svelte';
	import * as Card from '#lib/components/ui/card/index.js';
	import { KINDS, entityRows } from '#lib/features/import/imports.js';

	type Props = { kind: ImportKind; rows: RequestRow[] };

	let { kind, rows }: Props = $props();

	const SHOWN = 200; // a discography reads thousands of songs; the panel shows the newest ones

	const entities = $derived(entityRows(rows, kind));
	const visible = $derived(entities.slice(0, SHOWN));

	const DOT = {
		success: 'bg-success',
		warning: 'bg-warning',
		destructive: 'bg-destructive',
		default: 'bg-subtle'
	};
</script>

<Card.Root class="[--card-spacing:--spacing(4)]">
	<Card.Header>
		<Card.Title class="text-sm">{KINDS[kind].many}</Card.Title>
		<Card.Action class="text-xs text-muted-foreground tabular-nums">{entities.length}</Card.Action>
	</Card.Header>

	<Card.Content>
		<ul
			class="h-56 space-y-0.5 overflow-auto text-sm"
			aria-label="{KINDS[kind].many} of the import"
		>
			{#each visible as entity (entity.genius_id)}
				<li class="flex min-w-0 items-center gap-2 py-0.5">
					<span
						class="size-1.5 shrink-0 rounded-full {DOT[entity.tone]}"
						title={entity.status_code === null ? 'No answer' : String(entity.status_code)}
						aria-hidden="true"
					></span>
					<span class="min-w-0 flex-1 truncate" title={entity.name}>
						{#if entity.page_url}
							<ExtLink href={entity.page_url} class="hover:underline">{entity.name}</ExtLink>
						{:else}
							{entity.name}
						{/if}
					</span>
					<span class="shrink-0 font-mono text-xs text-subtle tabular-nums">
						{entity.status_code ?? 'net'}
					</span>
				</li>
			{:else}
				<li class="flex h-full items-center justify-center text-xs text-subtle">
					Nothing read yet
				</li>
			{/each}
		</ul>
		{#if entities.length > SHOWN}
			<p class="pt-2 text-center text-xs text-subtle">
				Newest {SHOWN} of {entities.length}
			</p>
		{/if}
	</Card.Content>
</Card.Root>
