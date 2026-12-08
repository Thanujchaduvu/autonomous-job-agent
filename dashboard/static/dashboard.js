const views = [...document.querySelectorAll(".view")];
const navigation = [...document.querySelectorAll("nav a")];
const pageTitle = document.getElementById("page-title");

function showView() {
  if (location.hash === "#main") return;
  const current = views.find(view => "#" + view.id === location.hash) || views[0];
  views.forEach(view => { view.hidden = view !== current; });
  navigation.forEach(link => {
    if (link.hash === "#" + current.id) {
      link.setAttribute("aria-current", "page");
      pageTitle.textContent = link.firstChild.textContent.trim();
    } else {
      link.removeAttribute("aria-current");
    }
  });
  document.title = pageTitle.textContent + " | Job Agent";
}

window.addEventListener("hashchange", showView);
showView();

const search = document.getElementById("job-search");
const source = document.getElementById("portal-filter");
const status = document.getElementById("status-filter");
const listings = [...document.querySelectorAll("[data-job]")];
const count = document.getElementById("listing-count");
const empty = document.getElementById("no-matches");

function filterListings() {
  const query = search.value.trim().toLowerCase();
  let visible = 0;
  listings.forEach(row => {
    const matches = row.dataset.search.toLowerCase().includes(query)
      && (!source.value || row.dataset.portal === source.value)
      && (!status.value || row.dataset.status === status.value);
    row.hidden = !matches;
    if (matches) visible++;
  });
  count.textContent = visible + " of " + listings.length + " shown";
  empty.hidden = visible > 0;
}

search.addEventListener("input", filterListings);
source.addEventListener("change", filterListings);
status.addEventListener("change", filterListings);
filterListings();

document.getElementById("refresh").addEventListener("click", () => location.reload());
