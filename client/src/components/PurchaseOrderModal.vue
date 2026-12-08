<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" role="dialog" aria-modal="true" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ isView ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}</h3>
            <button class="close-button" :aria-label="t('common.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="item-header">
              <h4 class="item-name">{{ translateProductName(backlogItem.item_name) }}</h4>
              <div class="item-meta">
                <span class="item-sku">SKU: {{ backlogItem.item_sku }}</span>
                <span class="item-sku">{{ backlogItem.order_id }}</span>
                <span class="shortage-chip">{{ t('purchaseOrder.shortage') }}: {{ shortage }} {{ t('purchaseOrder.units') }}</span>
              </div>
            </div>

            <div v-if="loadingPO" class="state-message">{{ t('common.loading') }}</div>

            <div v-if="error" class="error-message" role="alert">{{ error }}</div>

            <!-- View mode -->
            <div v-if="isView && !loadingPO && existingPO" class="info-grid">
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.poNumber') }}</div>
                <div class="info-value mono">{{ existingPO.id }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                <div class="info-value"><span class="badge info">{{ existingPO.status }}</span></div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.supplier') }}</div>
                <div class="info-value">{{ existingPO.supplier_name }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                <div class="info-value">{{ existingPO.quantity }} {{ t('purchaseOrder.units') }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.unitCostDisplay') }}</div>
                <div class="info-value">{{ formatCurrencyWithDecimals(existingPO.unit_cost, currentCurrency, 2) }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.totalCost') }}</div>
                <div class="info-value">{{ formatCurrencyWithDecimals(existingPO.quantity * existingPO.unit_cost, currentCurrency, 2) }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                <div class="info-value">{{ formatDate(existingPO.expected_delivery_date) }}</div>
              </div>
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                <div class="info-value">{{ formatDate(existingPO.created_date) }}</div>
              </div>
              <div v-if="existingPO.notes" class="info-item full">
                <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                <div class="info-value">{{ existingPO.notes }}</div>
              </div>
            </div>

            <!-- Create mode -->
            <form v-else-if="!isView" id="po-form" class="po-form" @submit.prevent="submit">
              <div class="form-field full">
                <label for="po-supplier">{{ t('purchaseOrder.supplier') }}</label>
                <input id="po-supplier" v-model.trim="form.supplier_name" type="text" :placeholder="t('purchaseOrder.supplierPlaceholder')" :disabled="submitting" />
              </div>
              <div class="form-field">
                <label for="po-quantity">{{ t('purchaseOrder.quantity') }}</label>
                <input id="po-quantity" v-model.number="form.quantity" type="number" min="1" step="1" :disabled="submitting" />
              </div>
              <div class="form-field">
                <label for="po-unit-cost">{{ t('purchaseOrder.unitCost') }}</label>
                <input id="po-unit-cost" v-model.number="form.unit_cost" type="number" min="0.01" step="0.01" :disabled="submitting" />
              </div>
              <div class="form-field full">
                <label for="po-date">{{ t('purchaseOrder.expectedDelivery') }}</label>
                <input id="po-date" v-model="form.expected_delivery_date" type="date" :disabled="submitting" />
              </div>
              <div class="form-field full">
                <label for="po-notes">{{ t('purchaseOrder.notes') }}</label>
                <textarea id="po-notes" v-model="form.notes" rows="3" :placeholder="t('purchaseOrder.notesPlaceholder')" :disabled="submitting"></textarea>
              </div>
              <div class="total-row full">
                <span class="info-label">{{ t('purchaseOrder.totalCost') }}</span>
                <span class="total-value">{{ formatCurrencyWithDecimals(totalCost, currentCurrency, 2) }}</span>
              </div>
            </form>
          </div>

          <div class="modal-footer">
            <button type="button" class="btn-secondary" :disabled="submitting" @click="close">
              {{ isView ? t('common.close') : t('common.cancel') }}
            </button>
            <button v-if="!isView" type="submit" form="po-form" class="btn-primary" :disabled="submitting">
              {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'
import { api } from '../api'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  backlogItem: { type: Object, default: null },
  mode: {
    type: String,
    default: 'create',
    validator: (value) => ['create', 'view'].includes(value)
  }
})

const emit = defineEmits(['close', 'po-created'])

const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

const submitting = ref(false)
const loadingPO = ref(false)
const error = ref(null)
const existingPO = ref(null)

const form = reactive({
  supplier_name: '',
  quantity: 1,
  unit_cost: null,
  expected_delivery_date: '',
  notes: ''
})

const isView = computed(() => props.mode === 'view')

const shortage = computed(() => {
  if (!props.backlogItem) return 0
  return Math.max(0, props.backlogItem.quantity_needed - props.backlogItem.quantity_available)
})

const totalCost = computed(() => {
  const qty = Number(form.quantity)
  const cost = Number(form.unit_cost)
  if (!Number.isFinite(qty) || !Number.isFinite(cost)) return 0
  return qty * cost
})

const formatDate = (dateString) => {
  if (!dateString) return '-'
  const date = new Date(dateString)
  if (isNaN(date.getTime())) return '-'
  const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
  return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
}

const resetForm = () => {
  form.supplier_name = ''
  form.quantity = Math.max(1, shortage.value)
  form.unit_cost = null
  form.expected_delivery_date = ''
  form.notes = ''
}

const loadExisting = async () => {
  existingPO.value = null
  const item = props.backlogItem
  if (!item) return
  if (item.purchase_order) {
    existingPO.value = item.purchase_order
    return
  }
  loadingPO.value = true
  try {
    existingPO.value = await api.getPurchaseOrderByBacklogItem(item.id)
  } catch (err) {
    error.value = t('purchaseOrder.loadFailed')
    console.error('Failed to load purchase order:', err)
  } finally {
    loadingPO.value = false
  }
}

watch(
  () => [props.isOpen, props.backlogItem, props.mode],
  () => {
    if (!props.isOpen || !props.backlogItem) return
    error.value = null
    submitting.value = false
    if (isView.value) {
      loadExisting()
    } else {
      resetForm()
    }
  },
  { immediate: true }
)

const submit = async () => {
  if (submitting.value) return
  const quantity = Number(form.quantity)
  const unitCost = Number(form.unit_cost)
  const valid =
    form.supplier_name &&
    Number.isInteger(quantity) && quantity > 0 &&
    Number.isFinite(unitCost) && unitCost > 0 &&
    form.expected_delivery_date &&
    !isNaN(new Date(form.expected_delivery_date).getTime())
  if (!valid) {
    error.value = t('purchaseOrder.required')
    return
  }

  submitting.value = true
  error.value = null
  try {
    const po = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.supplier_name,
      quantity,
      unit_cost: unitCost,
      expected_delivery_date: form.expected_delivery_date,
      notes: form.notes || null
    })
    emit('po-created', po)
  } catch (err) {
    error.value = t('purchaseOrder.createFailed')
    console.error('Failed to create purchase order:', err)
  } finally {
    submitting.value = false
  }
}

const close = () => {
  if (submitting.value) return
  emit('close')
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 600px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem 2rem;
}

.item-header {
  padding-bottom: 1.25rem;
  border-bottom: 1px solid #e2e8f0;
  margin-bottom: 1.5rem;
}

.item-name {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0 0 0.5rem 0;
}

.item-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.75rem;
}

.item-sku {
  font-size: 0.813rem;
  color: #64748b;
  font-family: 'Monaco', 'Courier New', monospace;
}

.shortage-chip {
  padding: 0.125rem 0.625rem;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  background: #fecaca;
  color: #991b1b;
}

.state-message {
  color: #64748b;
  font-size: 0.875rem;
  padding: 0.5rem 0;
}

.error-message {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  font-size: 0.875rem;
  margin-bottom: 1rem;
}

.po-form,
.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.full {
  grid-column: 1 / -1;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.form-field label,
.info-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.form-field input,
.form-field textarea {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.875rem;
  font-family: inherit;
  color: #0f172a;
  background: white;
  resize: vertical;
}

.form-field input:focus,
.form-field textarea:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.form-field input:disabled,
.form-field textarea:disabled {
  background: #f8fafc;
  color: #64748b;
}

.total-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 1rem;
  border-top: 1px solid #e2e8f0;
}

.total-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.badge {
  display: inline-block;
  padding: 0.125rem 0.625rem;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 600;
}

.badge.info {
  background: #dbeafe;
  color: #1e40af;
}

.modal-footer {
  padding: 1.25rem 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover:not(:disabled) {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-secondary:disabled,
.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
