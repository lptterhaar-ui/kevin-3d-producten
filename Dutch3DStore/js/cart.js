document.addEventListener("DOMContentLoaded", () => {
    const cartItems = document.querySelector("#cart-items");
    const emptyState = document.querySelector("#empty-cart");
    const subtotalEl = document.querySelector("#subtotal");
    const totalEl = document.querySelector("#total");

    function getCart() {
        return JSON.parse(localStorage.getItem("dutch3d_cart") || "[]");
    }

    function saveCart(cart) {
        localStorage.setItem("dutch3d_cart", JSON.stringify(cart));
        window.dispatchEvent(new Event("cart:updated"));
    }

    function updateTotals(cart) {
        const subtotal = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
        const total = subtotal + 3.95;
        if (subtotalEl) subtotalEl.textContent = `€${subtotal.toFixed(2).replace(".", ",")}`;
        if (totalEl) totalEl.textContent = `€${total.toFixed(2).replace(".", ",")}`;
    }

    function renderCart() {
        const cart = getCart();
        if (!cart.length) {
            cartItems.innerHTML = "";
            if (emptyState) emptyState.style.display = "block";
            if (subtotalEl) subtotalEl.textContent = "€0,00";
            if (totalEl) totalEl.textContent = "€0,00";
            return;
        }

        if (emptyState) emptyState.style.display = "none";
        cartItems.innerHTML = cart.map(item => `
            <div class="cart-item">
                <img src="${item.image}" alt="${item.name}">
                <div class="cart-item-info">
                    <h3>${item.name}</h3>
                    ${item.customText ? `<p class="custom-note">Naam: ${item.customText}</p>` : ""}
                    <p>€${item.price.toFixed(2).replace(".", ",")} per stuk</p>
                </div>
                <div class="quantity-controls">
                    <button data-action="decrease" data-id="${item.id}" data-custom="${item.customText}">−</button>
                    <span>${item.quantity}</span>
                    <button data-action="increase" data-id="${item.id}" data-custom="${item.customText}">+</button>
                </div>
                <button class="remove-btn" data-action="remove" data-id="${item.id}" data-custom="${item.customText}">Verwijderen</button>
            </div>
        `).join("");
        updateTotals(cart);
    }

    cartItems.addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;

        const cart = getCart();
        const action = button.dataset.action;
        const id = Number(button.dataset.id);
        const customText = button.dataset.custom || "";

        if (action === "increase") {
            const item = cart.find(entry => entry.id === id && entry.customText === customText);
            if (item) item.quantity += 1;
        }

        if (action === "decrease") {
            const item = cart.find(entry => entry.id === id && entry.customText === customText);
            if (item && item.quantity > 1) item.quantity -= 1;
            else {
                const index = cart.findIndex(entry => entry.id === id && entry.customText === customText);
                if (index >= 0) cart.splice(index, 1);
            }
        }

        if (action === "remove") {
            const index = cart.findIndex(entry => entry.id === id && entry.customText === customText);
            if (index >= 0) cart.splice(index, 1);
        }

        saveCart(cart);
        renderCart();
    });

    document.querySelector("#clear-cart")?.addEventListener("click", () => {
        saveCart([]);
        renderCart();
    });

    renderCart();
});