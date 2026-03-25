/* Daily Sale Record Book — App JS */

// Auto-dismiss alerts
document.querySelectorAll('.alert').forEach(el => {
  setTimeout(() => { el.style.opacity = '0'; el.style.transition = 'opacity .5s'; setTimeout(() => el.remove(), 500); }, 4000);
});

// ---- Sale Items dynamic rows ----
function addItemRow(productName, qty, price, unit, productId) {
  const tbody = document.getElementById('items-tbody');
  if (!tbody) return;
  const idx = tbody.querySelectorAll('tr').length;
  const row = document.createElement('tr');
  row.innerHTML = `
    <td>
      <input list="product-list" name="item_name[]" class="item-name"
             value="${productName || ''}" placeholder="Product name" required/>
      <input type="hidden" name="item_product_id[]" class="item-pid" value="${productId || ''}"/>
    </td>
    <td><input type="number" name="item_qty[]" class="item-qty" value="${qty || 1}" min="0.01" step="any" required/></td>
    <td><input type="number" name="item_price[]" class="item-price" value="${price || ''}" min="0" step="any" placeholder="0.00" required/></td>
    <td>
      <select name="item_unit[]" class="item-unit">
        <option value="pcs" ${unit==='pcs'?'selected':''}>pcs</option>
        <option value="kg"  ${unit==='kg'?'selected':''}>kg</option>
        <option value="box" ${unit==='box'?'selected':''}>box</option>
        <option value="set" ${unit==='set'?'selected':''}>set</option>
        <option value="ltr" ${unit==='ltr'?'selected':''}>ltr</option>
        <option value="mtr" ${unit==='mtr'?'selected':''}>mtr</option>
      </select>
    </td>
    <td class="item-total">0.00</td>
    <td><span class="remove-row" onclick="removeRow(this)">✕</span></td>
  `;
  tbody.appendChild(row);
  bindRowEvents(row);
  updateTotals();
}

function removeRow(btn) {
  const tbody = document.getElementById('items-tbody');
  if (tbody && tbody.querySelectorAll('tr').length > 1) {
    btn.closest('tr').remove();
    updateTotals();
  }
}

function bindRowEvents(row) {
  row.querySelectorAll('.item-qty, .item-price').forEach(inp => {
    inp.addEventListener('input', updateTotals);
  });
  // Auto-fill price from product list
  const nameInput = row.querySelector('.item-name');
  if (nameInput) {
    nameInput.addEventListener('change', function() {
      const val = this.value;
      const opt = document.querySelector(`#product-list option[value="${val}"]`);
      if (opt) {
        row.querySelector('.item-price').value = opt.dataset.price || '';
        row.querySelector('.item-unit').value  = opt.dataset.unit  || 'pcs';
        row.querySelector('.item-pid').value   = opt.dataset.id    || '';
        updateTotals();
      }
    });
  }
}

function updateTotals() {
  const tbody = document.getElementById('items-tbody');
  if (!tbody) return;
  let subtotal = 0;
  tbody.querySelectorAll('tr').forEach(row => {
    const qty   = parseFloat(row.querySelector('.item-qty')?.value)   || 0;
    const price = parseFloat(row.querySelector('.item-price')?.value) || 0;
    const line  = qty * price;
    const cell  = row.querySelector('.item-total');
    if (cell) cell.textContent = line.toFixed(2);
    subtotal += line;
  });
  const discountEl = document.getElementById('discount');
  const discount   = parseFloat(discountEl?.value) || 0;
  const total      = subtotal - discount;
  const subEl  = document.getElementById('subtotal-display');
  const totEl  = document.getElementById('total-display');
  if (subEl) subEl.textContent = subtotal.toFixed(2);
  if (totEl) totEl.textContent = total.toFixed(2);
}

// Bind discount change
document.addEventListener('DOMContentLoaded', function() {
  const disc = document.getElementById('discount');
  if (disc) disc.addEventListener('input', updateTotals);

  // Init first row if items table exists and empty
  const tbody = document.getElementById('items-tbody');
  if (tbody && tbody.querySelectorAll('tr').length === 0) {
    addItemRow();
  }
  updateTotals();
});

// ---- Confirm delete ----
function confirmDelete(formId) {
  if (confirm('Are you sure you want to delete this record? This cannot be undone.')) {
    document.getElementById(formId).submit();
  }
}

// ---- Print page ----
function printPage() { window.print(); }
