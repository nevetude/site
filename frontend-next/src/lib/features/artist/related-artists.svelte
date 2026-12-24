<script lang="ts">
	import { resolve } from '$app/paths';
	import type { MemberOut } from '#lib/api/client.js';
	import ExtLink from '#lib/components/ext-link.svelte';
	import Thumb from '#lib/components/thumb.svelte';
	import { Badge } from '#lib/components/ui/badge/index.js';
	import { byPriority, roleLabel } from '#lib/features/artist/roles.js';
	import { formatPeriod } from '#lib/utils/format.js';

	// The members of a group, or the groups of a member, as round chips big enough for the name and the meta
	// line (roles and the time in the group). The name of a stub artist leads to Genius; the rest of the chip
	// still opens its page here. The chips stand without a heading; `title` names the list for a screen reader only.
	let { title, artists }: { title: string; artists: MemberOut[] } = $props();
</script>

{#if artists.length}
	<section class="space-y-3" aria-label={title}>
		<div class="flex flex-wrap gap-3">
			{#each artists as member (member.artist.id)}
				{@const period = formatPeriod(member)}
				{@const roles = byPriority(member.roles).map(roleLabel)}
				{@const meta = [roles.join(' · '), period].filter(Boolean).join(' · ')}
				{@const ext = member.artist.import_state === 'stub' ? member.artist.genius_url : null}
				{@const own = resolve('/artists/[id]', { id: String(member.artist.id) })}
				<svelte:element
					this={ext ? 'div' : 'a'}
					href={ext ? undefined : own}
					class="flex items-center gap-3 rounded-full bg-card py-2.5 pr-5 pl-2.5 hover:bg-muted/60{ext
						? ' relative'
						: ''}"
				>
					{#if ext}
						<a href={own} aria-label={member.artist.base_name} class="absolute inset-0 z-10"></a>
					{/if}
					<Thumb
						src={member.artist.cover_url}
						name={member.artist.base_name}
						class="size-10 rounded-full"
					/>
					<span class="min-w-0 max-w-64">
						<span class="flex items-center gap-2">
							{#if ext}
								<ExtLink
									href={ext}
									class="relative z-20 min-w-0 truncate text-sm font-medium text-foreground"
								>
									{member.artist.base_name}
								</ExtLink>
							{:else}
								<span class="min-w-0 truncate text-sm font-medium text-foreground"
									>{member.artist.base_name}</span
								>
							{/if}
							{#if member.artist.import_state === 'stub'}<Badge>Stub</Badge>{/if}
						</span>
						{#if meta}
							<span class="block truncate text-xs text-subtle tabular-nums">{meta}</span>
						{/if}
					</span>
				</svelte:element>
			{/each}
		</div>
	</section>
{/if}