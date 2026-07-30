let products = [];

const fallbackProducts = [
    {
        id: 1,
        name: "3D Sleutelhanger",
        price: 4.95,
        category: "Sleutelhangers",
        image: "https://placehold.co/400x400?text=Sleutelhanger",
        description: "Stevige 3D-geprinte sleutelhanger.",
        customizable: true,
        customLabel: "Naam op de sleutelhanger"
    },
    {
        id: 2,
        name: "Naamplaatje",
        price: 9.95,
        category: "Naamplaatjes",
        image: "https://placehold.co/400x400?text=Naamplaatje",
        description: "Persoonlijk naamplaatje uit de 3D-printer.",
        customizable: true,
        customLabel: "Tekst voor het naamplaatje"
    },
    {
        id: 3,
        name: "Desk Organizer",
        price: 19.95,
        category: "Bureau",
        image: "https://placehold.co/400x400?text=Desk+Organizer",
        description: "Houd je bureau netjes met deze organizer.",
        customizable: false
    },
    {
        id: 4,
        name: "Mini Kamerplant",
        price: 12.95,
        category: "Decoratie",
        image: "https://placehold.co/400x400?text=Kamerplant",
        description: "Leuk decoratie-item voor jouw bureau of kamer.",
        customizable: false
    }
];

async function loadProducts() {
    try {
        const response = await fetch("/api/products");
        if (!response.ok) throw new Error("Backend unavailable");
        products = await response.json();
    } catch (error) {
        products = fallbackProducts;
    }
    window.products = products;
    window.dispatchEvent(new Event("products:loaded"));
}

window.loadProducts = loadProducts;
window.products = products;