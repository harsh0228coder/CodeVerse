// AI Chatbot Assistant
class Chatbot {
    constructor() {
        this.isOpen = false;
        this.init();
    }

    init() {
        this.createChatbotUI();
        this.attachEventListeners();
        this.addWelcomeMessage();
    }

    createChatbotUI() {
        const chatbotHTML = `
            <div class="chatbot-toggle" id="chatbotToggle">
                <svg viewBox="0 0 24 24">
                    <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z"/>
                </svg>
            </div>
            <div class="chatbot-container" id="chatbotContainer">
                <div class="chatbot-header">
                    <h3>CodeVerse Assistant</h3>
                    <button class="chatbot-close" id="chatbotClose">&times;</button>
                </div>
                <div class="chatbot-messages" id="chatbotMessages"></div>
                <div class="chatbot-input-area">
                    <input type="text" class="chatbot-input" id="chatbotInput" placeholder="Write a message...">
                    <button class="chatbot-send" id="chatbotSend">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="white">
                            <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
                        </svg>
                    </button>
                </div>
            </div>
        `;
        document.body.insertAdjacentHTML('beforeend', chatbotHTML);
    }

    attachEventListeners() {
        document.getElementById('chatbotToggle').addEventListener('click', () => this.toggle());
        document.getElementById('chatbotClose').addEventListener('click', () => this.toggle());
        document.getElementById('chatbotSend').addEventListener('click', () => this.sendMessage());
        document.getElementById('chatbotInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.sendMessage();
        });
    }

    toggle() {
        this.isOpen = !this.isOpen;
        document.getElementById('chatbotContainer').classList.toggle('active');
        
        // Clear chat history when closing
        if (!this.isOpen) {
            this.clearChat();
        }
    }

    clearChat() {
        const messagesDiv = document.getElementById('chatbotMessages');
        messagesDiv.innerHTML = '';
        this.addWelcomeMessage();
    }

    addWelcomeMessage() {
        this.addBotMessage("Hi! I'm your CodeVerse assistant. How can I help you today?");
        this.showQuickReplies([
            "How to create a post?",
            "How to connect with users?",
            "How to message someone?",
            "Account settings"
        ]);
    }

    addBotMessage(message) {
        const messagesDiv = document.getElementById('chatbotMessages');
        const messageHTML = `
            <div class="chatbot-message bot">
                <div class="message-bubble">${message}</div>
            </div>
        `;
        messagesDiv.insertAdjacentHTML('beforeend', messageHTML);
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }

    addUserMessage(message) {
        const messagesDiv = document.getElementById('chatbotMessages');
        const messageHTML = `
            <div class="chatbot-message user">
                <div class="message-bubble">${message}</div>
            </div>
        `;
        messagesDiv.insertAdjacentHTML('beforeend', messageHTML);
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }

    showQuickReplies(replies) {
        const messagesDiv = document.getElementById('chatbotMessages');
        const quickRepliesDiv = document.createElement('div');
        quickRepliesDiv.className = 'quick-replies';
        
        replies.forEach(reply => {
            const button = document.createElement('button');
            button.className = 'quick-reply-btn';
            button.textContent = reply;
            button.addEventListener('click', () => this.handleQuickReply(reply));
            quickRepliesDiv.appendChild(button);
        });
        
        messagesDiv.appendChild(quickRepliesDiv);
        messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }

    handleQuickReply(reply) {
        this.addUserMessage(reply);
        this.processMessage(reply);
    }

    sendMessage() {
        const input = document.getElementById('chatbotInput');
        const message = input.value.trim();
        if (!message) return;

        this.addUserMessage(message);
        input.value = '';
        
        setTimeout(() => this.processMessage(message), 500);
    }

    processMessage(message) {
        const lowerMessage = message.toLowerCase();
        
        // Post-related queries
        if (lowerMessage.includes('post') || lowerMessage.includes('create') || lowerMessage.includes('share')) {
            this.addBotMessage("To create a post:\n1. Click the 'Create Post' button on the home page\n2. Write your content or add code\n3. Add tags (optional)\n4. Click 'Post' to share");
            this.showQuickReplies(["How to delete a post?", "How to add code?", "Main menu"]);
        }
        // Connection-related queries
        else if (lowerMessage.includes('connect') || lowerMessage.includes('follow') || lowerMessage.includes('friend')) {
            this.addBotMessage("To connect with users:\n1. Visit their profile\n2. Click the 'Connect' button\n3. They'll receive a notification\n\nYou can find users in the 'Network' section.");
            this.showQuickReplies(["How to disconnect?", "Find users", "Main menu"]);
        }
        // Messaging queries
        else if (lowerMessage.includes('message') || lowerMessage.includes('chat') || lowerMessage.includes('dm')) {
            this.addBotMessage("To message someone:\n1. Go to Messages page\n2. Click on a user or search for them\n3. Type your message and send\n\nYou can also create group chats!");
            this.showQuickReplies(["Create group chat?", "Delete messages?", "Main menu"]);
        }
        // Settings queries
        else if (lowerMessage.includes('setting') || lowerMessage.includes('account') || lowerMessage.includes('profile')) {
            this.addBotMessage("Account settings:\n• Edit Profile: Update your info and photo\n• Privacy: Control who sees your content\n• Change Password: Update your password\n• Email Settings: Verify or change email");
            this.showQuickReplies(["Change password?", "Privacy settings?", "Main menu"]);
        }
        // Delete post
        else if (lowerMessage.includes('delete') && lowerMessage.includes('post')) {
            this.addBotMessage("To delete a post:\n1. Find your post\n2. Click the three dots (⋮) menu\n3. Select 'Delete'\n4. Confirm deletion");
            this.showQuickReplies(["Create post?", "Main menu"]);
        }
        // Code snippets
        else if (lowerMessage.includes('code') || lowerMessage.includes('snippet')) {
            this.addBotMessage("To share code:\n1. Create a post and click 'Add Code'\n2. Select programming language\n3. Paste your code\n4. Add description and post\n\nVisit the Snippets page to browse code!");
            this.showQuickReplies(["View snippets", "Main menu"]);
        }
        // Projects
        else if (lowerMessage.includes('project') || lowerMessage.includes('collaborate')) {
            this.addBotMessage("Projects feature:\n• Create projects and find team members\n• AI suggests matching developers\n• Built-in team chat\n• Track project progress\n\nVisit the Projects page to get started!");
            this.showQuickReplies(["Create project?", "Main menu"]);
        }
        // Jobs
        else if (lowerMessage.includes('job') || lowerMessage.includes('career') || lowerMessage.includes('hire')) {
            this.addBotMessage("Jobs section:\n• Post job openings\n• Search for opportunities\n• Filter by location and type\n• Apply directly\n\nCheck out the Jobs page!");
            this.showQuickReplies(["Post a job?", "Main menu"]);
        }
        // Notifications
        else if (lowerMessage.includes('notification') || lowerMessage.includes('alert')) {
            this.addBotMessage("Notifications:\n• Get notified for likes, comments, connections\n• Click the bell icon to view\n• Mark as read or delete\n• Real-time updates");
            this.showQuickReplies(["Turn off notifications?", "Main menu"]);
        }
        // Password
        else if (lowerMessage.includes('password') && lowerMessage.includes('change')) {
            this.addBotMessage("To change password:\n1. Go to Settings\n2. Find 'Change Password' section\n3. Enter current password\n4. Enter new password (min 8 chars, 1 number, 1 uppercase, 1 special char)\n5. Confirm and save");
            this.showQuickReplies(["Forgot password?", "Main menu"]);
        }
        // Privacy
        else if (lowerMessage.includes('privacy')) {
            this.addBotMessage("Privacy settings:\n• Profile visibility (public/private)\n• Show/hide email\n• Show/hide activity status\n\nGo to Settings > Privacy to customize.");
            this.showQuickReplies(["Account settings", "Main menu"]);
        }
        // Group chat
        else if (lowerMessage.includes('group')) {
            this.addBotMessage("To create a group chat:\n1. Go to Messages\n2. Click 'Create Group'\n3. Add members\n4. Name your group\n5. Start chatting!");
            this.showQuickReplies(["Message someone?", "Main menu"]);
        }
        // Disconnect
        else if (lowerMessage.includes('disconnect')) {
            this.addBotMessage("To disconnect from a user:\n1. Visit their profile\n2. Click 'Connected' button\n3. Confirm disconnect");
            this.showQuickReplies(["How to connect?", "Main menu"]);
        }
        // Find users
        else if (lowerMessage.includes('find') && lowerMessage.includes('user')) {
            this.addBotMessage("To find users:\n1. Click 'Network' in the navigation\n2. Browse suggested users\n3. Use search to find specific people\n4. Click on profiles to view details");
            this.showQuickReplies(["How to connect?", "Main menu"]);
        }
        // Add code
        else if (lowerMessage.includes('add') && lowerMessage.includes('code')) {
            this.addBotMessage("To add code to a post:\n1. Click 'Create Post'\n2. Click the code icon\n3. Select programming language\n4. Paste your code\n5. Add description and post");
            this.showQuickReplies(["Create post?", "Main menu"]);
        }
        // View snippets
        else if (lowerMessage.includes('view') && lowerMessage.includes('snippet')) {
            this.addBotMessage("To view code snippets:\n1. Click 'Snippets' in navigation\n2. Browse public snippets\n3. Click to view full code\n4. Like or comment on snippets");
            this.showQuickReplies(["Share code?", "Main menu"]);
        }
        // Create project
        else if (lowerMessage.includes('create') && lowerMessage.includes('project')) {
            this.addBotMessage("To create a project:\n1. Go to Projects page\n2. Click 'Create Project'\n3. Fill in title and description\n4. Add required skills\n5. Set max team members\n6. Submit");
            this.showQuickReplies(["Join project?", "Main menu"]);
        }
        // Join project
        else if (lowerMessage.includes('join') && lowerMessage.includes('project')) {
            this.addBotMessage("To join a project:\n1. Browse Projects page\n2. Find a project that matches your skills\n3. Click 'Join Project'\n4. You'll be added to the team chat");
            this.showQuickReplies(["Create project?", "Main menu"]);
        }
        // Post job
        else if (lowerMessage.includes('post') && lowerMessage.includes('job')) {
            this.addBotMessage("To post a job:\n1. Go to Jobs page\n2. Click 'Post Job'\n3. Fill in company name, title, location\n4. Add job description and requirements\n5. Submit");
            this.showQuickReplies(["Apply for job?", "Main menu"]);
        }
        // Apply for job
        else if (lowerMessage.includes('apply')) {
            this.addBotMessage("To apply for a job:\n1. Browse Jobs page\n2. Find a job you're interested in\n3. Click 'Apply'\n4. Your application will be submitted");
            this.showQuickReplies(["Post a job?", "Main menu"]);
        }
        // Delete messages
        else if (lowerMessage.includes('delete') && lowerMessage.includes('message')) {
            this.addBotMessage("To delete messages:\n1. Go to Messages\n2. Open a conversation\n3. Hover over your message\n4. Click delete icon\n5. Confirm deletion");
            this.showQuickReplies(["Send message?", "Main menu"]);
        }
        // Turn off notifications
        else if (lowerMessage.includes('turn off') || lowerMessage.includes('disable')) {
            this.addBotMessage("To manage notifications:\n1. Go to Settings\n2. Find Notifications section\n3. Toggle notification preferences\n4. Save changes");
            this.showQuickReplies(["Account settings", "Main menu"]);
        }
        // Forgot password
        else if (lowerMessage.includes('forgot') && lowerMessage.includes('password')) {
            this.addBotMessage("If you forgot your password:\n1. Go to login page\n2. Click 'Forgot Password'\n3. Enter your email\n4. Check email for reset link\n5. Create new password");
            this.showQuickReplies(["Change password?", "Main menu"]);
        }
        // Help/Support
        else if (lowerMessage.includes('help') || lowerMessage.includes('support') || lowerMessage.includes('problem')) {
            this.addBotMessage("I'm here to help! What do you need assistance with?");
            this.showQuickReplies(["How to create a post?", "How to connect with users?", "How to message someone?", "Account settings"]);
        }
        // Main menu
        else if (lowerMessage.includes('main') || lowerMessage.includes('menu') || lowerMessage.includes('start')) {
            this.addBotMessage("What would you like to know about?");
            this.showQuickReplies(["Posts & Content", "Connections", "Messaging", "Projects", "Jobs", "Settings"]);
        }
        // Posts & Content
        else if (lowerMessage.includes('posts') || lowerMessage.includes('content')) {
            this.addBotMessage("Posts & Content options:");
            this.showQuickReplies(["How to create a post?", "How to delete a post?", "How to add code?", "Main menu"]);
        }
        // Connections
        else if (lowerMessage.includes('connections')) {
            this.addBotMessage("Connection options:");
            this.showQuickReplies(["How to connect with users?", "How to disconnect?", "Find users", "Main menu"]);
        }
        // Messaging
        else if (lowerMessage.includes('messaging')) {
            this.addBotMessage("Messaging options:");
            this.showQuickReplies(["How to message someone?", "Create group chat?", "Delete messages?", "Main menu"]);
        }
        // Projects
        else if (lowerMessage.includes('projects')) {
            this.addBotMessage("Project options:");
            this.showQuickReplies(["Create project?", "Join project?", "Main menu"]);
        }
        // Jobs
        else if (lowerMessage.includes('jobs')) {
            this.addBotMessage("Jobs options:");
            this.showQuickReplies(["Post a job?", "Apply for job?", "Main menu"]);
        }
        // Settings
        else if (lowerMessage.includes('settings')) {
            this.addBotMessage("Settings options:");
            this.showQuickReplies(["Change password?", "Privacy settings?", "Account settings", "Main menu"]);
        }
        // Greeting
        else if (lowerMessage.includes('hi') || lowerMessage.includes('hello') || lowerMessage.includes('hey')) {
            this.addBotMessage("Hello! How can I assist you today?");
            this.showQuickReplies(["Show main menu", "I need help"]);
        }
        // Thanks
        else if (lowerMessage.includes('thank') || lowerMessage.includes('thanks')) {
            this.addBotMessage("You're welcome! Feel free to ask if you need anything else. 😊");
            this.showQuickReplies(["Main menu"]);
        }
        // Default response
        else {
            this.addBotMessage("I'm not sure about that. Here are some topics I can help with:");
            this.showQuickReplies(["Posts & Content", "Connections", "Messaging", "Account settings"]);
        }
    }
}

// Initialize chatbot when page loads
let chatbot;
document.addEventListener('DOMContentLoaded', () => {
    chatbot = new Chatbot();
});
