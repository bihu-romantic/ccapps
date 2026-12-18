<script setup>
import { inject, computed, watch, nextTick } from "vue";
import { useI18n } from 'vue-i18n';
import { useForecastsStore } from './stores/forecastsStore.js';
import ForecastSelection from "@/components/ForecastSelection.vue";
import ForcastDetails from "@/components/ForcastDetails.vue";
import ErrorDialog from '@common/components/ErrorDialog.vue';
import { useBootstrapTooltips } from '@common/useBootstrapTooltips.js';

const store = useForecastsStore();
const { t } = useI18n();

const showErrorDialog = computed({
  get: () => !!store.error && store.error.showError,
  set: (value) => {
    if (!value) {
      store.error = { showError: false, message: '', details: '', type: 'error', title: '' };
    }
  }
});

// const globalVar = inject('getURLprefix');

const { initTooltips } = useBootstrapTooltips({ autoDispose: false });

// Reinitialize tooltips when tab changes
watch(() => store.showTab, async () => {
  await nextTick();
  initTooltips();
});

// Reinitialize tooltips when buckets change
watch(() => store.buckets, async (newBuckets) => {
  if (newBuckets && newBuckets.length > 0) {
    await nextTick();
    initTooltips();
  }
});

</script>

<template>
  <main>
    <div>
      <div class="row mb-3">
        <ForecastSelection />
      </div>
      <div class="row mb-3">
        <ForcastDetails />
      </div>
      <ErrorDialog
          v-model="showErrorDialog"
          :title="t(store.error?.title || 'Error')"
          :message="store.error?.message ? t(store.error.message) : ''"
          :details="store.error?.details || ''"
          :type="store.error?.type || 'error'"
          :show-details="!!(store.error?.details)"
      >
        <template #actions>
          <button type="button" class="btn btn-primary" @click="showErrorDialog = false">{{ t('Close') }}</button>
        </template>
      </ErrorDialog>
    </div>
  </main>
</template>

