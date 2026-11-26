/* Галерея в карточках (наведение мыши и свайп), избранное и миниатюры на странице растения */
(function () {
  "use strict";

  // ---------- карточки: переключение фото ----------
  function initCard(box) {
    var slides = box.querySelectorAll(".pc-slide");
    var bars = box.parentNode.querySelectorAll(".pc-bar");
    if (slides.length < 2) return;
    var current = 0;

    function show(index) {
      if (index === current) return;
      slides[current].classList.remove("active");
      if (bars[current]) bars[current].classList.remove("active");
      current = index;
      slides[current].classList.add("active");
      if (bars[current]) bars[current].classList.add("active");
    }

    // компьютер: положение курсора по ширине фото выбирает ракурс
    box.addEventListener("mousemove", function (e) {
      var rect = box.getBoundingClientRect();
      var index = Math.floor(((e.clientX - rect.left) / rect.width) * slides.length);
      show(Math.max(0, Math.min(slides.length - 1, index)));
    });
    box.addEventListener("mouseleave", function () { show(0); });

    // телефон: свайп влево/вправо
    var startX = null;
    box.addEventListener("touchstart", function (e) { startX = e.touches[0].clientX; }, { passive: true });
    box.addEventListener("touchend", function (e) {
      if (startX === null) return;
      var dx = e.changedTouches[0].clientX - startX;
      startX = null;
      if (Math.abs(dx) > 40) show(Math.max(0, Math.min(slides.length - 1, current + (dx < 0 ? 1 : -1))));
    });
  }
  document.querySelectorAll("[data-gallery]").forEach(initCard);

  // ---------- избранное (хранится в браузере) ----------
  var KEY = "plantFavs";
  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; }
  }
  function save(ids) {
    try { localStorage.setItem(KEY, JSON.stringify(ids)); } catch (e) { /* хранилище недоступно */ }
  }
  function paint() {
    var ids = load();
    document.querySelectorAll(".js-fav").forEach(function (btn) {
      var on = ids.indexOf(Number(btn.dataset.id)) !== -1;
      var icon = btn.querySelector("i");
      btn.classList.toggle("on", on);
      if (icon) { icon.classList.toggle("bi-heart-fill", on); icon.classList.toggle("bi-heart", !on); }
    });
    var counter = document.getElementById("favCount");
    if (counter) { counter.textContent = ids.length; counter.classList.toggle("d-none", ids.length === 0); }
  }
  document.addEventListener("click", function (e) {
    var btn = e.target.closest(".js-fav");
    if (!btn) return;
    e.preventDefault();
    var id = Number(btn.dataset.id), ids = load(), pos = ids.indexOf(id);
    if (pos === -1) ids.push(id); else ids.splice(pos, 1);
    save(ids);
    paint();
  });
  paint();

  // страница «Избранное»: если адрес без списка, подставляем сохраненные id
  var favPage = document.getElementById("favPage");
  if (favPage && !favPage.dataset.hasIds) {
    var ids = load();
    if (ids.length) window.location.replace(window.location.pathname + "?ids=" + ids.join(","));
  }

  // ---------- страница растения: подсветка активной миниатюры ----------
  var carousel = document.getElementById("plantCarousel");
  var thumbs = document.getElementById("plantThumbs");
  if (carousel && thumbs) {
    carousel.addEventListener("slide.bs.carousel", function (e) {
      thumbs.querySelectorAll(".pc-thumb").forEach(function (t, i) { t.classList.toggle("active", i === e.to); });
    });
  }
})();
