<script lang="ts">
	import { Input } from '#lib/components/ui/input/index.js';
	import ResetButton from '#lib/features/edit/reset-button.svelte';
	import ResetField from '#lib/features/edit/reset-field.svelte';

	// The title and the subtitle of an album or a song in the edit mode, in the place of the title of the page. `compact`
	// keeps them in the room of the title, a little smaller and with the look of fields elsewhere: the title becomes a
	// frame of its own, and the subtitle stands under it. A frame takes half of the width by default and grows with the
	// text it holds.
	type Draft = {
		baseName: string;
		variant: string;
		reset: { title: boolean; variant: boolean };
		edited(field: string): boolean;
	};
	type Props = { draft?: Draft | null; placeholder: string; compact?: boolean };

	let { draft = $bindable(null), placeholder, compact = false }: Props = $props();
</script>

{#if draft}
	{#if compact}
		<div class="space-y-1.5">
			<div class="flex min-w-0 items-center gap-0.5">
				<Input
					bind:value={draft.baseName}
					aria-label="Title"
					disabled={draft.reset.title}
					class="h-[1.5rem] w-auto max-w-[calc(100%_-_2rem)] min-w-[50%] field-sizing-content px-2.5 py-0 text-[1rem] leading-none"
				/>
				<ResetButton
					edited={draft.edited('base_name')}
					bind:reset={draft.reset.title}
					label="title"
					class="size-[1.5rem]"
				/>
			</div>
			<div class="flex min-w-0 items-center gap-0.5">
				<Input
					bind:value={draft.variant}
					aria-label="Subtitle"
					{placeholder}
					disabled={draft.reset.variant}
					class="h-[1.5rem] w-auto max-w-[calc(100%_-_2rem)] min-w-[50%] field-sizing-content px-2.5 py-0"
				/>
				<ResetButton
					edited={draft.edited('variant')}
					bind:reset={draft.reset.variant}
					label="subtitle"
					class="size-[1.5rem]"
				/>
			</div>
		</div>
	{:else}
		<ResetField edited={draft.edited('base_name')} bind:reset={draft.reset.title} label="title">
			<Input
				bind:value={draft.baseName}
				aria-label="Title"
				disabled={draft.reset.title}
				class="h-auto border-transparent py-1 text-[1.2rem] font-bold md:text-[1.2rem]"
			/>
		</ResetField>
		<ResetField edited={draft.edited('variant')} bind:reset={draft.reset.variant} label="subtitle">
			<Input
				bind:value={draft.variant}
				aria-label="Subtitle"
				{placeholder}
				disabled={draft.reset.variant}
				class="border-transparent"
			/>
		</ResetField>
	{/if}
{/if}
