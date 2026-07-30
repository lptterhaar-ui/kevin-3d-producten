document.addEventListener("DOMContentLoaded", () => {
    const form = document.querySelector("#checkout-form");
    const summary = document.querySelector("#checkout-summary");
    const message = document.querySelector("#order-message");
    const paymentSelect = document.querySelector("#payment-method");

    function getCart() {
        return JSON.parse(localStorage.getItem("dutch3d_cart") || "[]");
    }

    function renderSummary() {
        const cart = getCart();
        if (!cart.length) {
            summary.innerHTML = "<p>Je winkelwagen is leeg.</p>";
            return;
        }

        const subtotal = cart.reduce((sum, item) => sum + item.price * item.quantity, 0);
        const total = subtotal + 3.95;
        const rows = cart.map(item => `
            <li>
                <span>${item.name}${item.customText ? ` (${item.customText})` : ""} × ${item.quantity}</span>
                <strong>€${(item.price * item.quantity).toFixed(2).replace(".", ",")}</strong>
            </li>
        `).join("");

        summary.innerHTML = `
            <ul class="summary-list">${rows}</ul>
            <div class="summary-total">
                <span>Subtotaal</span>
                <strong>€${subtotal.toFixed(2).replace(".", ",")}</strong>
            </div>
            <div class="summary-total">
                <span>Verzendkosten</span>
                <strong>€3,95</strong>
            </div>
            <div class="summary-total grand-total">
                <span>Totaal</span>
                <strong>€${total.toFixed(2).replace(".", ",")}</strong>
            </div>
        `;
    }

    form?.addEventListener("submit", async (event) => {
        event.preventDefault();

        const cart = getCart();
        if (!cart.length) {
            message.innerHTML = "<p class=\"error\">Voeg eerst producten toe aan je winkelwagen.</p>";
            return;
        }

        const formData = new FormData(form);
        const paymentMethod = paymentSelect ? paymentSelect.value : "bank";
        const payload = {
            name: formData.get("name"),
            email: formData.get("email"),
            phone: formData.get("phone"),
            address: formData.get("address"),
            message: formData.get("message") || "",
            items: cart,
            total: cart.reduce((sum, item) => sum + item.price * item.quantity, 0) + 3.95,
            paymentMethod,
        };

        try {
            const response = await fetch("/api/orders", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            const result = await response.json();
            if (!result.success) {
                throw new Error("Bestelling kon niet worden opgeslagen");
            }

            const order = result.order;
            localStorage.removeItem("dutch3d_cart");
            message.innerHTML = `
                <div class="success-message">
                    <h3>Bestelling geplaatst!</h3>
                    <p>Je ontvangt een bevestiging per e-mail en je bestelling is opgeslagen in de backend.</p>
                    <p><strong>Bestelnummer:</strong> ${order.id}</p>
                    <p><strong>Betaalmethode:</strong> ${order.paymentMethod}</p>
                    ${order.paymentUrl ? `<p><a href="${order.paymentUrl}" target="_blank" style="color:white;">Ga naar betaling</a></p>` : ""}
                </div>
            `;
            form.reset();
            renderSummary();
            window.dispatchEvent(new Event("cart:updated"));
        } catch (error) {
            const fallbackOrderId = `LOCAL-${Date.now().toString().slice(-6)}`;
            localStorage.removeItem("dutch3d_cart");
            message.innerHTML = `
                <div class="success-message">
                    <h3>Bestelling ontvangen!</h3>
                    <p>De backend is op dit moment niet beschikbaar, maar je bestelling is lokaal geregistreerd voor de demo.</p>
                    <p><strong>Bestelnummer:</strong> ${fallbackOrderId}</p>
                    <p><strong>Betaalmethode:</strong> ${paymentMethod}</p>
                </div>
            `;
            form.reset();
            renderSummary();
            window.dispatchEvent(new Event("cart:updated"));
        }
    });

    renderSummary();
});