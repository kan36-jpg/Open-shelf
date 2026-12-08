(function () {
  "use strict";
  const grid = document.getElementById("book-results");
  if (!grid) return;

  const panel = document.createElement("section");
  panel.id = "reading-list";
  panel.className = "featured";
  const title = document.createElement("h2");
  title.textContent = "My Reading List";
  const open = document.createElement("button");
  open.type = "button";
  open.className = "btn btn-primary";
  open.textContent = "View My Reading List";
  const message = document.createElement("p");
  message.setAttribute("role", "status");
  message.setAttribute("aria-live", "polite");
  const list = document.createElement("ul");
  panel.append(title, open, message, list);
  document.querySelector("main").appendChild(panel);

  function token() {
    return window.OpenShelfAuth
      ? window.OpenShelfAuth.getAccessToken() : null;
  }

  async function api(path, method) {
    const access = token();
    if (!access) throw new Error("Please log in to use your reading list.");
    const response = await fetch("/api/reading-list" + path, {
      method: method,
      headers: { Authorization: "Bearer " + access },
      cache: "no-store",
      signal: AbortSignal.timeout(15000)
    });
    if (response.status === 401) {
      list.replaceChildren();
      throw new Error("Your session has expired. Please log in again.");
    }
    if (!response.ok) throw new Error("Could not update your list. Please try again.");
    if (access !== token()) throw new Error("Your session changed. Please try again.");
    return response.json();
  }

  async function loadList() {
    list.replaceChildren();
    message.textContent = "Loading your reading list...";
    try {
      const data = await api("", "GET");
      data.books.forEach(function (book) {
        const row = document.createElement("li");
        const label = document.createElement("p");
        label.textContent = book.title + " — " + book.author;
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "btn btn-outline";
        remove.textContent = "Remove";
        remove.addEventListener("click", async function () {
          remove.disabled = true;
          try {
            await api("/" + book.id, "DELETE");
            await loadList();
          } catch (error) {
            message.textContent = error.message;
          } finally {
            remove.disabled = false;
          }
        });
        row.append(label, remove);
        list.appendChild(row);
      });
      message.textContent = data.books.length
        ? data.books.length + " saved book(s)."
        : "Your list is empty. Search for a book and click Save to Reading List.";
    } catch (error) {
      message.textContent = error.message;
    }
  }

  function addSaveButtons() {
    grid.querySelectorAll(".book-card[data-book-id]").forEach(function (card) {
      if (card.querySelector("[data-save-book]")) return;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-primary";
      button.dataset.saveBook = card.dataset.bookId;
      button.textContent = "Save to Reading List";
      button.addEventListener("click", async function () {
        button.disabled = true;
        try {
          await api("/" + card.dataset.bookId, "POST");
          message.textContent = "Book saved to your reading list.";
          button.textContent = "Saved";
        } catch (error) {
          message.textContent = error.message;
          panel.scrollIntoView({ block: "start" });
        } finally {
          button.disabled = false;
        }
      });
      card.appendChild(button);
    });
  }

  open.addEventListener("click", loadList);
  new MutationObserver(addSaveButtons).observe(grid, {
    childList: true, subtree: true
  });
  addSaveButtons();
})();
