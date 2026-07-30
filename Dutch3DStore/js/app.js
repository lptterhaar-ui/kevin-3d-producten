document.addEventListener("DOMContentLoaded", () => {
    const cartCount = document.querySelector("[data-cart-count]");
    const shopGrid = document.querySelector("#product-list");
    const feedback = document.querySelector("#feedback");

    function updateCartCount() {
        const cart = JSON.parse(localStorage.getItem("dutch3d_cart") || "[]");
        const count = cart.reduce((sum, item) => sum + item.quantity, 0);
        if (cartCount) {
            cartCount.textContent = count;
            cartCount.style.display = count > 0 ? "inline-flex" : "none";
        }
    }

    window.addEventListener("cart:updated", updateCartCount);

    function showFeedback(message) {
        if (!feedback) return;
        feedback.textContent = message;
        feedback.classList.add("show");
        clearTimeout(showFeedback.timeout);
        showFeedback.timeout = setTimeout(() => feedback.classList.remove("show"), 2200);
    }

    function addToCart(productId, customText) {
        const cart = JSON.parse(localStorage.getItem("dutch3d_cart") || "[]");
        const product = products.find(item => item.id === productId);
        if (!product) return;

        const existing = cart.find(item => item.id === productId && item.customText === customText);
        if (existing) {
            existing.quantity += 1;
        } else {
            cart.push({
                id: product.id,
                name: product.name,
                price: product.price,
                image: product.image,
                quantity: 1,
                customText: customText || ""
            });
        }

        localStorage.setItem("dutch3d_cart", JSON.stringify(cart));
        updateCartCount();
        showFeedback(`${product.name} toegevoegd aan je winkelwagen`);
    }

    function renderProducts() {
        if (!shopGrid || !products.length) return;
        shopGrid.innerHTML = products.map(product => `
            <article class="product-card">
                <img src="${product.image}" alt="${product.name}">
                <div class="product-info">
                    <h2>${product.name}</h2>
                    <p>${product.description}</p>
                    <div class="price">€${product.price.toFixed(2).replace(".", ",")}</div>
                    ${product.customizable ? `
                        <label class="custom-input">
                            <span>${product.customLabel}</span>
                            <input type="text" placeholder="Typ hier je naam" data-custom-text="${product.id}">
                        </label>
                    ` : ""}
                    <button class="add-btn" data-product-id="${product.id}">Toevoegen</button>
                </div>
            </article>
        `).join("");
    }

    if (shopGrid) {
        shopGrid.addEventListener("click", (event) => {
            const button = event.target.closest(".add-btn");
            if (!button) return;
            const productId = Number(button.dataset.productId);
            const input = shopGrid.querySelector(`[data-custom-text="${productId}"]`);
            const customText = input ? input.value.trim() : "";
            addToCart(productId, customText);
        });
    }

    window.addEventListener("products:loaded", renderProducts);
    updateCartCount();
    if (!products.length) {
        loadProducts();
    } else {
        renderProducts();
    }
});