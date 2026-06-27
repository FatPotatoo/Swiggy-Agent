const ws = new WebSocket("ws://localhost:8000/ws");
const chatMessages = document.getElementById("chat-messages");
const resultsContent = document.getElementById("results-content");
const resultsHeader = document.getElementById("results-header");
const sendBtn = document.getElementById("send-btn");
const userInput = document.getElementById("user-input");
const statusEl = document.getElementById("status");

// ── WebSocket events ──

ws.onopen = () => {
  statusEl.textContent = "Connecting...";
};

ws.onclose = () => {
  statusEl.textContent = "Disconnected";
  statusEl.className = "status connecting";
  sendBtn.disabled = true;
};

let streamingBubble = null; // the message bubble currently being streamed into

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);

  switch (data.type) {
    case "ready":
      statusEl.textContent = `Ready · ${data.tool_count} tools`;
      statusEl.className = "status ready";
      sendBtn.disabled = false;
      addAgentMessage("Hi! I'm your Swiggy assistant. Ask me to find restaurants, browse menus, or manage your cart.");
      break;

    case "token":
      // Append each token to the streaming bubble as it arrives
      if (!streamingBubble) {
        removeThinkingMessages();
        streamingBubble = document.createElement("div");
        streamingBubble.className = "message agent";
        streamingBubble._raw = "";
        chatMessages.appendChild(streamingBubble);
      }
      streamingBubble._raw += data.content;
      streamingBubble.innerHTML = streamingBubble._raw.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
      chatMessages.scrollTop = chatMessages.scrollHeight;
      break;

    case "tool_call":
      // Only show thinking if we haven't started streaming a response yet
      if (!streamingBubble) {
        removeThinkingMessages();
        addThinkingMessage(toolLabel(data.tool));
      }
      statusEl.textContent = "Thinking...";
      statusEl.className = "status thinking";
      break;

    case "done":
      removeThinkingMessages();
      streamingBubble = null;
      statusEl.textContent = "Ready";
      statusEl.className = "status ready";
      break;

    case "addresses":
      renderAddresses(data.data);
      break;

    case "restaurants":
      removeThinkingMessages();
      renderRestaurants(data.data);
      break;

    case "menu":
      renderMenu(data.data);
      break;

    case "cart":
      renderCart(data.data);
      break;
  }
};

// ── Sending messages ──

function sendMessage() {
  const message = userInput.value.trim();
  if (!message || sendBtn.disabled) return;

  addUserMessage(message);
  ws.send(JSON.stringify({ message }));
  userInput.value = "";
}

userInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendMessage();
});

// ── Chat helpers ──

function addUserMessage(text) {
  const el = document.createElement("div");
  el.className = "message user";
  el.textContent = text;
  chatMessages.appendChild(el);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addAgentMessage(text) {
  const el = document.createElement("div");
  el.className = "message agent";
  el.innerHTML = text.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  chatMessages.appendChild(el);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addThinkingMessage(text) {
  const el = document.createElement("div");
  el.className = "message thinking";
  el.textContent = "⏳ " + text;
  chatMessages.appendChild(el);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function removeThinkingMessages() {
  document.querySelectorAll(".message.thinking").forEach(el => el.remove());
}

function toolLabel(toolName) {
  const labels = {
    get_addresses: "Fetching your saved addresses...",
    search_restaurants: "Searching for restaurants...",
    get_restaurant_menu: "Loading menu...",
    search_menu: "Searching menu items...",
    update_food_cart: "Updating cart...",
    get_food_cart: "Fetching cart...",
    flush_food_cart: "Clearing cart...",
    apply_food_coupon: "Applying coupon...",
    fetch_food_coupons: "Finding coupons...",
    place_food_order: "Placing order...",
    get_food_orders: "Fetching orders...",
    get_food_order_details: "Loading order details...",
    track_food_order: "Tracking delivery...",
  };
  return labels[toolName] || `Running ${toolName}...`;
}

// ── Results renderers ──

function renderAddresses(data) {
  resultsHeader.textContent = "Your Saved Addresses";
  resultsContent.innerHTML = "";

  const addresses = Array.isArray(data) ? data : (data?.addresses || data?.data || []);

  if (!addresses.length) {
    resultsContent.innerHTML = '<p class="empty-state">No saved addresses found.</p>';
    return;
  }

  addresses.forEach(addr => {
    const el = document.createElement("div");
    el.className = "restaurant-card";
    el.innerHTML = `
      <div class="restaurant-icon">📍</div>
      <div class="restaurant-info">
        <h3>${addr.tag || addr.annotation || addr.title || "Address"}</h3>
        <div class="restaurant-meta">
          <span>${addr.address || addr.full_address || addr.subtitle || ""}</span>
        </div>
      </div>
    `;
    resultsContent.appendChild(el);
  });
}

function renderRestaurants(data) {
  resultsHeader.textContent = "Restaurants";
  resultsContent.innerHTML = "";

  const restaurants = Array.isArray(data) ? data : (data?.restaurants || data?.data || []);

  if (!restaurants.length) {
    resultsContent.innerHTML = '<p class="empty-state">No restaurants found.</p>';
    return;
  }

  restaurants.forEach(r => {
    const card = document.createElement("div");
    card.className = "restaurant-card";
    card.innerHTML = `
      <div class="restaurant-icon">🍽️</div>
      <div class="restaurant-info">
        <h3>${r.name || r.restaurant_name || "Restaurant"}</h3>
        <div class="restaurant-meta">
          ${r.rating ? `<span class="rating">⭐ ${r.rating}</span>` : ""}
          ${r.delivery_time ? `<span>🕐 ${r.delivery_time} min</span>` : ""}
          ${r.cuisine_string || r.cuisine ? `<span>${r.cuisine_string || r.cuisine}</span>` : ""}
          ${r.cost_for_two ? `<span>₹${r.cost_for_two} for two</span>` : ""}
        </div>
      </div>
    `;
    resultsContent.appendChild(card);
  });
}

function renderMenu(data) {
  resultsHeader.textContent = "Menu";
  resultsContent.innerHTML = "";

  const categories = Array.isArray(data) ? data : (data?.categories || data?.menu || []);

  if (!categories.length) {
    resultsContent.innerHTML = '<p class="empty-state">Menu is empty.</p>';
    return;
  }

  categories.forEach(category => {
    const items = category.items || category.dishes || [];
    if (!items.length) return;

    const heading = document.createElement("div");
    heading.style.cssText = "font-weight:700; color:#333; margin:8px 0 4px; font-size:0.9rem;";
    heading.textContent = category.name || category.category_name || "Items";
    resultsContent.appendChild(heading);

    items.forEach(item => {
      const el = document.createElement("div");
      el.className = "menu-item";
      el.innerHTML = `
        <div class="menu-item-info">
          <h4>${item.name || item.item_name || "Item"}</h4>
          ${item.description ? `<p>${item.description}</p>` : ""}
        </div>
        <div class="menu-item-price">
          ${item.price || item.default_price ? `₹${item.price || item.default_price}` : ""}
        </div>
      `;
      resultsContent.appendChild(el);
    });
  });
}

function renderCart(data) {
  resultsHeader.textContent = "Your Cart";
  resultsContent.innerHTML = "";

  const items = Array.isArray(data) ? data : (data?.items || data?.cart_items || []);

  if (!items.length) {
    resultsContent.innerHTML = '<p class="empty-state">Your cart is empty.</p>';
    return;
  }

  let total = 0;

  items.forEach(item => {
    const price = item.price || item.total_price || 0;
    const qty = item.quantity || 1;
    total += price * qty;

    const el = document.createElement("div");
    el.className = "cart-item";
    el.innerHTML = `
      <div>
        <div class="cart-item-name">${item.name || item.item_name || "Item"}</div>
        <div class="cart-item-qty">Qty: ${qty}</div>
      </div>
      <div class="menu-item-price">₹${price}</div>
    `;
    resultsContent.appendChild(el);
  });

  const totalEl = document.createElement("div");
  totalEl.className = "cart-total";
  totalEl.textContent = `Total: ₹${total}`;
  resultsContent.appendChild(totalEl);
}
