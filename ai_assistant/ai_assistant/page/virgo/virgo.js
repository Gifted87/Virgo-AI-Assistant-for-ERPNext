frappe.pages['virgo'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Virgo',
		single_column: true
	});

	// Append main React mount point
	const container = $('<div id="ai-assistant-root"></div>').appendTo($(wrapper).find('.layout-main-section'));

	// Load standard Page CSS styles if needed, and our built React bundle CSS
	frappe.require('/assets/ai_assistant/css/ai_assistant.css');

	// Load built React bundle JS and bootstrap the app
	frappe.require('/assets/ai_assistant/js/virgo_app.js', function() {
		if (window.initAIAssistant) {
			window.initAIAssistant(container[0]);
		} else {
			container.html('<div class="text-center text-muted p-5">Failed to initialize AI Assistant React app.</div>');
		}
	});
};
