<script lang="ts">
	let { label, count }: { label: string; count: number } = $props();
</script>

<!-- A named count, such as a genre or a role and how many works it has. -->
<span
	class="inline-flex h-[22px] items-center gap-1 rounded-full bg-muted px-[10.5px] text-xs whitespace-nowrap text-foreground"
	>{label}<span class="font-mono text-subtle">{count}</span></span
>