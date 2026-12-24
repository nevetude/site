<script lang="ts" module>
	// The look of a chip of a filter, the same as on the first version of the site: a filled tile that lights up when on.
	export const chip = (on: boolean) =>
		`rounded-md px-2.5 py-1 text-[13px] outline-none focus-visible:shadow-[inset_0_0_0_1px_var(--color-focus)] ${on ? 'bg-foreground/15 text-foreground' : 'bg-muted text-foreground/60 hover:text-foreground'}`;
</script>

<script lang="ts">
	import { snapshot } from '$app/navigation';
	import { untrack, type Snippet } from 'svelte';
	import { groupRoles } from '#lib/utils/role-groups.js';
	import { watchWidth } from '#lib/utils/watch-size.js';

	// The roles to filter a list by; all the selected ones must match. The first `visible` roles are shown as one line,
	// the rest open with "+N more" by the categories of `role-groups`.
	type Props = {
		roles: { role: string; count: number }[];
		selected: string[];
		visible?: number;
		end?: Snippet; // pushed to the right end of the row
		snapshotId?: string;
	};

	let { roles, selected = $bindable(), visible = 10, end, snapshotId }: Props = $props();

	let all = $state(false);
	let opened = $state<Record<string, boolean>>({});
	const id = untrack(() => snapshotId);
	if (id !== undefined) {
		snapshot({
			id,
			capture: () => ({ all, opened }),
			restore: (value) => {
				all = value.all;
				opened = value.opened ?? {};
			}
		});
	}
	const shown = $derived(all ? roles : roles.slice(0, visible));

	const groups = $derived(groupRoles(roles));

	// The credit flags stand first without a category of their own; the line of the first named category is as long as
	// that category alone, and each next one follows the shorter of it and the category before.
	const CREDIT = 'Credit';
	const namedBefore = (i: number) => {
		for (let j = i - 1; j >= 0; j--) if (groups[j][0] !== CREDIT) return groups[j][0];
	};

	// The line above a group is as long as the shorter of it and the group before: it follows the buttons, not the
	// column. A group that fits two lines shows all its roles; one that does not keeps as many as fit and opens the
	// rest with its own "+N more".
	let widths = $state<Record<string, number>>({});
	const lineWidth = (group: string, previous?: string) =>
		previous === undefined
			? (widths[group] ?? 0)
			: Math.min(widths[previous] ?? 0, widths[group] ?? 0);

	let folded = $state<Record<string, number | undefined>>({});

	// Measured with every chip in place: how many of them stand on the first two lines. A chip's place is given up to
	// the "+N more" of the group, which follows them on the second line.
	function measureGroup(node: HTMLElement, key: string) {
		const group = key.slice(0, key.indexOf('|'));
		const measure = () => {
			const chips = [...node.querySelectorAll<HTMLElement>('[data-role-chip]')];
			if (!chips.length) return;
			const tops = chips.map((chip) => Math.round(chip.getBoundingClientRect().top));
			const lines = new Set([...new Set(tops)].slice(0, 2));
			const fit = tops.filter((top) => lines.has(top)).length;
			folded[group] = fit === chips.length ? chips.length : Math.max(1, fit - 1);
		};
		const again = () => {
			folded[group] = undefined;
			requestAnimationFrame(measure);
		};
		window.addEventListener('resize', again);
		requestAnimationFrame(measure);
		return {
			update() {
				again();
			},
			destroy() {
				window.removeEventListener('resize', again);
			}
		};
	}

	// New roles: measured again (the key of the action changes; see `measureGroup`).
	const signature = $derived(roles.map(({ role }) => role).join('\u0000'));

	const toggle = (role: string) =>
		(selected = selected.includes(role) ? selected.filter((r) => r !== role) : [...selected, role]);
</script>

{#snippet roleChip(role: string, count: number, hidden = false)}
	{@const on = selected.includes(role)}
	<button
		type="button"
		data-role-chip
		class:hidden
		aria-pressed={on}
		class={chip(on)}
		onclick={() => toggle(role)}
	>
		{role}
		<span class="font-mono text-foreground/40 tabular-nums">{count}</span>
	</button>
{/snippet}

{#if roles.length || end}
	{#if all && roles.length > visible && groups.length > 1}
		<!-- Opened, the credit flags come first without a line; every named category has a labelled line above it, as
		     long as the shorter of it and the named category before; a group too long for two lines opens on its own;
		     "less" and the toggle end the last one. -->
		<div data-role-filter class="flex flex-col gap-4">
			{#each groups as [group, list], i (group)}
				{@const openedHere = opened[group]}
				{@const limit = openedHere ? list.length : (folded[group] ?? list.length)}
				{#if group !== CREDIT}
					<div
						data-divider={group}
						class="flex items-center gap-2"
						style:width={`${lineWidth(group, namedBefore(i))}px`}
					>
						<span class="shrink-0 text-[12px] font-medium tracking-wide text-subtle/60"
							>{group}</span
						>
						<hr class="h-[2px] flex-1 rounded-full border-0 bg-subtle/60" aria-hidden="true" />
					</div>
				{/if}
				<div class="flex flex-wrap items-center gap-1.5">
					<div
						data-group={group}
						class="flex flex-wrap items-center gap-1.5"
						use:watchWidth={(width) => (widths[group] = width)}
						use:measureGroup={`${group}|${signature}`}
					>
						{#each list as { role, count }, j (role)}
							{@render roleChip(role, count, !openedHere && j >= limit)}
						{/each}
						{#if openedHere || limit < list.length}
							<button
								type="button"
								aria-expanded={openedHere}
								class="px-1 text-[13px] text-foreground/50 hover:text-foreground"
								onclick={() => (opened[group] = !openedHere)}
							>
								{openedHere ? 'less' : `+${list.length - limit} more`}
							</button>
						{/if}
					</div>
					{#if i === groups.length - 1}
						<button
							type="button"
							aria-expanded={all}
							class="px-1 text-[13px] text-foreground/50 hover:text-foreground"
							onclick={() => (all = false)}>less</button
						>
						{#if end}<div class="ml-auto flex items-center">{@render end()}</div>{/if}
					{/if}
				</div>
			{/each}
		</div>
	{:else}
		<!-- Closed, the roles are one line: the first ones only. -->
		<div data-role-filter class="flex flex-wrap items-center gap-1.5">
			{#each shown as { role, count } (role)}{@render roleChip(role, count)}{/each}
			{#if roles.length > visible}
				<button
					type="button"
					aria-expanded={all}
					class="px-1 text-[13px] text-foreground/50 hover:text-foreground"
					onclick={() => (all = !all)}
				>
					{all ? 'less' : `+${roles.length - visible} more`}
				</button>
			{/if}
			{#if end}<div class="ml-auto">{@render end()}</div>{/if}
		</div>
	{/if}
{/if}
