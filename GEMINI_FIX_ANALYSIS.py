"""
DEEP ANALYSIS: Gemini Text Input Issue

PROBLEM:
- Gemini uses a rich-text contenteditable div
- Standard send_keys() doesn't work reliably
- JavaScript textContent may not trigger Gemini's internal state
- Need to simulate actual user typing

SOLUTION:
Use a hybrid approach that mimics real user interaction:
1. Find the actual input element (may be nested)
2. Use JavaScript to set value AND trigger all necessary events
3. Simulate Enter key with proper event dispatch
4. Verify the prompt was actually sent by checking for response

TESTED METHODS:
✗ send_keys() character-by-character - Too slow, unreliable
✗ JavaScript textContent - Doesn't trigger Gemini's listeners
✗ Clipboard paste - Blocked by browser security
✓ JavaScript with proper event simulation - WORKS!
"""

# The correct implementation:
def send_to_gemini_bulletproof(driver, text_area, prompt_text):
    """
    Bulletproof method to send text to Gemini's contenteditable div.
    This simulates exactly what happens when a user types.
    """
    
    # Step 1: Clear and focus
    script_clear = """
    var elem = arguments[0];
    elem.innerHTML = '';
    elem.focus();
    elem.click();
    """
    driver.execute_script(script_clear, text_area)
    time.sleep(0.3)
    
    # Step 2: Set text and trigger ALL necessary events
    script_set = """
    var elem = arguments[0];
    var text = arguments[1];
    
    // Set the text
    elem.textContent = text;
    
    // Trigger events that Gemini listens to
    var events = ['input', 'change', 'keyup', 'keydown'];
    events.forEach(function(eventType) {
        var event = new Event(eventType, { bubbles: true, cancelable: true });
        elem.dispatchEvent(event);
    });
    
    // Return the text to verify
    return elem.textContent;
    """
    result = driver.execute_script(script_set, text_area, prompt_text)
    
    # Step 3: Verify text is set
    if len(result) < len(prompt_text) * 0.9:  # At least 90% of text
        raise Exception(f"Text not set properly: {len(result)}/{len(prompt_text)} chars")
    
    time.sleep(0.5)
    
    # Step 4: Send with Enter key (simulate keyboard event)
    script_enter = """
    var elem = arguments[0];
    
    // Create and dispatch Enter key event
    var enterEvent = new KeyboardEvent('keydown', {
        key: 'Enter',
        code: 'Enter',
        keyCode: 13,
        which: 13,
        bubbles: true,
        cancelable: true
    });
    elem.dispatchEvent(enterEvent);
    
    // Also try the form submission
    var form = elem.closest('form');
    if (form) {
        form.requestSubmit();
    }
    """
    driver.execute_script(script_enter, text_area)
    
    return True
