// Stänger mobilmenyn vid val av länk, klick utanför och Escape. Menyn fungerar även utan skriptet.
const menu = document.querySelector(".menu");
if (menu) {
  document.addEventListener("click", (e) => {
    if (menu.open && (!menu.contains(e.target) || e.target.closest("a"))) menu.open = false;
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.open) {
      menu.open = false;
      menu.querySelector("summary").focus();
    }
  });
}

// Bokningslänkar till Kaddio: börja alltid från i dag. Annars minns Kaddio datumet
// från en tidigare sökning och kan visa en vecka utan lediga tider.
document.addEventListener("click", (e) => {
  const a = e.target.closest("a[data-boka]");
  if (!a) return;
  const d = new Date();
  const url = new URL(a.href);
  url.searchParams.set("date", [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-"));
  a.href = url.toString();
});
