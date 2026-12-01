const edition = document.querySelector('#edition');
const rows = document.querySelector('#zone-prices');
const caption = document.querySelector('#table-date');
const status = document.querySelector('#history-status');
try {
  const response = await fetch(new URL('./data/nl-gas-history.json', import.meta.url));
  if (!response.ok) throw new Error('Archive unavailable');
  const archive = await response.json();
  function display() {
    const prices = archive.editions[edition.value];
    const fragment = document.createDocumentFragment();
    for (const [index, zone] of archive.zones.entries()) {
      const row = document.createElement('tr');
      const name = document.createElement('th');
      name.scope = 'row';
      name.textContent = zone.area;
      row.insertCell().textContent = zone.zone;
      row.append(name);
      row.insertCell().textContent = prices[index] === null ? 'Unavailable' : prices[index].toFixed(1);
      fragment.append(row);
    }
    rows.replaceChildren(fragment);
    caption.textContent = 'Maximum regular self-serve gasoline prices on ' + edition.value;
    status.textContent = 'Showing ' + prices.filter(price => price !== null).length + ' published prices.';
  }
  edition.addEventListener('change', display);
  edition.disabled = false;
} catch {
  status.textContent = 'Earlier dates could not be loaded. The provincial workbook contains the full archive.';
}
