<script lang="ts">
	import type { Job } from '#lib/api/client.js';
	import EntityPanel from '#lib/features/import/entity-panel.svelte';
	import { ImportJobs, RequestFeed } from '#lib/features/import/imports.svelte.js';
	import { isActive } from '#lib/features/import/imports.js';
	import JobCard from '#lib/features/import/job-card.svelte';
	import NewImport from '#lib/features/import/new-import.svelte';
	import RequestsDialog from '#lib/features/import/requests-dialog.svelte';
	import Stats from '#lib/features/import/stats.svelte';
	import { poll } from '#lib/utils/poll.js';

	const imports = new ImportJobs();

	let now = $state(Date.now());
	let logJob = $state<Job | null>(null);
	// The one that runs now (jobs go one at a time); the list is newest first.
	const running = $derived(imports.jobs.find((j) => j.status === 'running') ?? null);
	// The panels and the statistics follow the running job, or the latest one when nothing runs.
	const subject = $derived(running ?? imports.jobs[0] ?? null);
	// The dialog follows the live copy of the job, so it knows when the job has finished.
	const logActive = $derived(imports.jobs.some((j) => j.id === logJob?.id && isActive(j)));

	// The request log of the subject feeds the entity panels; only what is newer is asked each time.
	// The effect follows the id alone: the job object is replaced by every poll, the id is not.
	const subjectId = $derived(subject?.id);
	let feed = $state<RequestFeed | null>(null);
	$effect(() => {
		const id = subjectId;
		if (id === undefined) {
			feed = null;
			return;
		}
		const current = new RequestFeed(id);
		feed = current;
		return poll(
			() => current.refresh(),
			() => (subject && isActive(subject) ? 1000 : 5000)
		);
	});

	// A second while something runs (counters, clock), five seconds otherwise.
	$effect(() =>
		poll(
			async () => {
				await imports.refresh();
				now = Date.now();
			},
			() => (imports.active ? 1000 : 5000)
		)
	);
</script>

<!-- The import window and its history in the middle, the entities it reads on the left, the numbers on the right.
     On a narrow screen the import comes first. -->
<div
	class="grid grid-cols-1 items-start gap-6 lg:grid-cols-[12rem_minmax(0,1fr)_15rem] xl:grid-cols-[14rem_minmax(0,1fr)_17rem]"
>
	<div class="order-2 space-y-6 lg:order-1">
		<EntityPanel kind="artist" rows={feed?.rows ?? []} />
		<EntityPanel kind="album" rows={feed?.rows ?? []} />
		<EntityPanel kind="song" rows={feed?.rows ?? []} />
	</div>

	<div class="order-1 min-w-0 space-y-6 lg:order-2">
		<NewImport onstart={(body) => imports.start(body)} />

		<section class="space-y-4">
			{#if imports.offline}<p class="text-sm text-destructive">The backend does not answer</p>{/if}

			{#each imports.jobs as job (job.id)}
				<JobCard {job} oncancel={(j) => imports.cancel(j)} onlog={(j) => (logJob = j)} />
			{:else}
				<p class="rounded-xl bg-card p-10 text-center text-sm text-subtle">No imports yet</p>
			{/each}
		</section>
	</div>

	<div class="order-3 lg:sticky lg:top-16">
		<Stats job={subject} {now} monitor={imports.monitor} />
	</div>
</div>

<RequestsDialog job={logJob} active={logActive} onclose={() => (logJob = null)} />
