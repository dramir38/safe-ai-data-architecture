const conversation = document.getElementById('conversation');
const welcomeState = document.getElementById('welcomeState');
const form = document.getElementById('chatForm');
const input = document.getElementById('messageInput');
const sendButton = document.getElementById('sendButton');
const newChatBtn = document.getElementById('newChatBtn');

// Placeholder endpoint for the future backend/API integration.
// When the agent API is ready, replace this with its route.
const BACKEND_API_URL = '/api/query';

function addMessage(role, text) {
  let list = document.querySelector('.message-list');
  if (!list) {
    welcomeState?.remove();
    list = document.createElement('div');
    list.className = 'message-list';
    conversation.appendChild(list);
  }

  const message = document.createElement('div');
  message.className = `message ${role}`;
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;
  message.appendChild(bubble);
  list.appendChild(message);
  conversation.scrollTop = conversation.scrollHeight;
}

function setLoading(loading) {
  sendButton.disabled = loading;
  input.disabled = loading;
  sendButton.textContent = loading ? '…' : '↑';
}

async function sendMessage(text) {
  addMessage('user', text);
  setLoading(true);

  try {
    if (!BACKEND_API_URL) {
      // UI-only draft: simulate an agent response until the API is connected.
      await new Promise(resolve => setTimeout(resolve, 700));
      addMessage('assistant', 'I received your request. The security layer will validate the generated data request before approved results are returned.');
      return;
    }

    const response = await fetch(BACKEND_API_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: text })
    });

    if (!response.ok) throw new Error(`Request failed: ${response.status}`);
    const data = await response.json();
    addMessage('assistant', data.response ?? data.message ?? 'The agent returned no response.');
  } catch (error) {
    addMessage('assistant', 'The request could not be completed. Please check that the agent service is running and try again.');
    console.error(error);
  } finally {
    setLoading(false);
  }
}

form.addEventListener('submit', event => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || sendButton.disabled) return;
  input.value = '';
  input.style.height = 'auto';
  sendMessage(text);
});

// Enter sends the message; Shift + Enter adds a new line
input.addEventListener('keydown', event => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener('input', () => {
  input.style.height = 'auto';
  input.style.height = `${Math.min(input.scrollHeight, 140)}px`;
});

document.querySelectorAll('.suggestion').forEach(button => {
  button.addEventListener('click', () => {
    const prompt = button.dataset.prompt;
    input.value = prompt;
    input.focus();
    input.dispatchEvent(new Event('input'));
  });
});

newChatBtn.addEventListener('click', () => {
  conversation.innerHTML = `
    <div class="welcome" id="welcomeState">
      <div class="welcome-icon">✦</div>
      <h2>How can I help with your data?</h2>
      <p>Ask a question in plain language. The agent will generate a request, validate it through the security layer, and return only approved data.</p>
      <div class="suggestions">
        <button class="suggestion" data-prompt="Show me the top 5 customers by total payment amount."><span>↗</span><div><strong>Top customers</strong><small>Find the highest-value customers</small></div></button>
        <button class="suggestion" data-prompt="How many rentals were made in each month?"><span>▥</span><div><strong>Rental activity</strong><small>Summarize rentals by month</small></div></button>
        <button class="suggestion" data-prompt="Show me the number of films in each category."><span>◫</span><div><strong>Category breakdown</strong><small>Explore available categories</small></div></button>
      </div>
    </div>`;

  document.querySelectorAll('.suggestion').forEach(button => {
    button.addEventListener('click', () => {
      input.value = button.dataset.prompt;
      input.focus();
      input.dispatchEvent(new Event('input'));
    });
  });
});
