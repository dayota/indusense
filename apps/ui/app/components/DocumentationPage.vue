<script setup lang="ts">
import type { BreadcrumbItem } from '@nuxt/ui'
const props = defineProps<{ title: string; home?: boolean }>()
const breadcrumbs = computed<BreadcrumbItem[]>(() => props.home
  ? [{ label: 'Documentation', icon: 'i-lucide-library' }]
  : [{ label: 'Documentation', icon: 'i-lucide-library', to: '/documentation' }, { label: props.title }])
</script>

<template>
  <UDashboardPanel id="documentation" role="main">
    <template #header>
      <UDashboardNavbar :title="title">
        <template #leading><UDashboardSidebarCollapse /></template>
      </UDashboardNavbar>
      <UDashboardToolbar>
        <UBreadcrumb :items="breadcrumbs" />
      </UDashboardToolbar>
    </template>
    <template #body>
      <div class="mx-auto w-full max-w-7xl space-y-6">
        <DocumentationNavigation />
        <slot />
      </div>
    </template>
  </UDashboardPanel>
</template>
