<script lang="ts">
	import Plus from '@lucide/svelte/icons/plus';
	import X from '@lucide/svelte/icons/x';
	import type { ArtistRole } from '#lib/api/client.js';
	import * as Select from '#lib/components/ui/select/index.js';
	import { byPriority, roleLabel, ROLES } from '#lib/features/artist/roles.js';

	// The roles of a member in a group: a member may have several, shown in the order of `roles.ts`, and a role may be
	// taken away again. A member that is added starts as an Artist (see `members-editor.svelte`).
	let { roles = $bindable(), name }: { roles: ArtistRole[]; name: string } = $props();

	let next = $state('');
	const left = $derived(ROLES.filter((role) => !roles.includes(role.value)));

	function add(role: string) {
		if (role) roles = byPriority([...roles, role as ArtistRole]);
		next = '';
	}
</script>

<div class="flex flex-wrap items-center gap-1">
	{#each roles as role (role)}
		<span
			class="inline-flex h-6 items-center gap-1 rounded-md bg-accent pr-0.5 pl-2 text-xs text-foreground/80"
		>
			{roleLabel(role)}
			<button
				type="button"
				class="rounded p-0.5 text-muted-foreground hover:text-foreground"
				aria-label="Take the role {roleLabel(role)} from {name}"
				onclick={() => (roles = roles.filter((one) => one !== role))}
			>
				<X class="size-3" />
			</button>
		</span>
	{/each}
	{#if !roles.length}
		<span class="text-[11px] text-subtle">No role</span>
	{/if}
	{#if left.length}
		<Select.Root bind:value={next} onValueChange={add}>
			<Select.Trigger
				size="sm"
				chevron={false}
				class="h-6 gap-1 border-transparent bg-transparent px-1.5 text-xs text-muted-foreground"
				aria-label="Add a role to {name}"
			>
				<Plus class="size-3" /> Role
			</Select.Trigger>
			<Select.Content>
				{#each left as role (role.value)}
					<Select.Item value={role.value} label={role.label} />
				{/each}
			</Select.Content>
		</Select.Root>
	{/if}
</div>
