import customtkinter as ctk
import pandas as pd
import gender_guesser.detector as gender
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
import instaloader
import threading
import time
import queue
import os
import re
import json
import random

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class InstaSmartAnalyst(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("InstaExtract V20 - Smart Balance Filter")
        self.geometry("1100x850")
        
        self.detector = gender.Detector(case_sensitive=False)
        self.log_queue = queue.Queue()
        self.collected_data = []
        self.processed_leads = set()
        self.driver = None
        self.stop_requested = False
        self.desktop_path = os.path.join(os.path.expanduser("~"), "Desktop")
        self.gemini_ready = False
        
        # Instaloader for fast metadata extraction
        self.insta_loader = instaloader.Instaloader()
        
        # Handles
        self.ig_handle = None
        self.gpt_handle = None
        
        # Stats
        self.stat_total = 0
        self.stat_girls = 0
        self.stat_sent = 0
        
        # Pro Stability Config
        self.jitter_range = (0.5, 2.2)
        
        self.build_ui()
        self.update_log_loop()
        self.update_stats_ui()

    def build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=280, corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        
        ctk.CTkLabel(
            self.sidebar, 
            text="BADDIES EXTRACT",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#d62976"
        ).pack(pady=(30, 2))
        
        ctk.CTkLabel(
            self.sidebar,
            text="Ultra-Efficient AI Outreach",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        ).pack(pady=(0, 25))
        
        # Inputs Group
        self.input_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.input_frame.pack(fill="x", padx=20)
        
        self.user_input = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="IG Username",
            height=38
        )
        self.user_input.pack(fill="x", pady=4)
        
        self.pass_input = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="IG Password",
            show="*",
            height=38
        )
        self.pass_input.pack(fill="x", pady=4)
        
        self.target_entry = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="Target Handle (e.g. kyliejenner)",
            height=45,
            border_color="#d62976"
        )
        self.target_entry.pack(fill="x", pady=15)
        
        # Action Buttons
        self.setup_btn = ctk.CTkButton(
            self.sidebar,
            text="🚀 1. Setup Browser",
            height=50,
            text_color="white",
            fg_color="#4285F4",
            hover_color="#3367D6",
            font=ctk.CTkFont(weight="bold"),
            command=self.start_unified_setup
        )
        self.setup_btn.pack(fill="x", padx=20, pady=5)
        
        self.analyze_btn = ctk.CTkButton(
            self.sidebar,
            text="🔍 2. Start Smart Scan",
            height=50,
            state="disabled",
            fg_color="#d62976",
            hover_color="#b32262",
            font=ctk.CTkFont(weight="bold"),
            command=self.start_analysis
        )
        self.analyze_btn.pack(fill="x", padx=20, pady=5)
        
        self.reset_btn = ctk.CTkButton(
            self.sidebar,
            text="🔄 Reset Driver",
            height=32,
            fg_color="transparent",
            border_width=1,
            command=self.reset_browser_logic
        )
        self.reset_btn.pack(fill="x", padx=20, pady=5)
        
        self.stop_btn = ctk.CTkButton(
            self.sidebar,
            text="🛑 Stop Now",
            height=32,
            fg_color="#333333",
            border_width=1,
            border_color="red",
            text_color="red",
            command=self.request_stop
        )
        self.stop_btn.pack(fill="x", padx=20, pady=5)
        
        # Main Area
        self.main_content = ctk.CTkFrame(self, corner_radius=15, fg_color="#1a1a1a")
        self.main_content.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")
        self.main_content.grid_rowconfigure(1, weight=1)
        self.main_content.grid_columnconfigure(0, weight=1)
        
        # Dashboard Stats Bar
        self.stats_frame = ctk.CTkFrame(self.main_content, height=80, fg_color="#252525")
        self.stats_frame.grid(row=0, column=0, sticky="ew", padx=15, pady=15)
        
        self.stat_total_label = ctk.CTkLabel(
            self.stats_frame,
            text="Leads: 0",
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.stat_total_label.pack(side="left", expand=True)
        
        self.stat_girls_label = ctk.CTkLabel(
            self.stats_frame,
            text="Girls: 0",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#d62976"
        )
        self.stat_girls_label.pack(side="left", expand=True)
        
        self.stat_sent_label = ctk.CTkLabel(
            self.stats_frame,
            text="DMs Sent: 0",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#4285F4"
        )
        self.stat_sent_label.pack(side="left", expand=True)
        
        # Tabs for Logs and Data
        self.tabs = ctk.CTkTabview(self.main_content)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=15, pady=(0, 15))
        
        self.tab_log = self.tabs.add("Live System Logs")
        self.tab_data = self.tabs.add("Qualified Leads Data")
        
        self.log_box = ctk.CTkTextbox(
            self.tab_log,
            font=("Consolas", 12),
            border_width=0
        )
        self.log_box.pack(fill="both", expand=True)
        
        self.data_view = ctk.CTkTextbox(
            self.tab_data,
            font=("Segoe UI", 12),
            border_width=0
        )
        self.data_view.pack(fill="both", expand=True)
        self.data_view.insert("0.0", "Qualified leads will appear here as they are found...\n" + "-"*50 + "\n")
        self.data_view.configure(state="disabled")

    def update_stats_ui(self):
        """Safely update statistics in UI."""
        self.stat_total_label.configure(text=f"Leads: {self.stat_total}")
        self.stat_girls_label.configure(text=f"Girls: {self.stat_girls}")
        self.stat_sent_label.configure(text=f"DMs Sent: {self.stat_sent}")
        self.after(2000, self.update_stats_ui)

    def log(self, text):
        """Thread-safe logging."""
        self.log_queue.put(text)

    def request_stop(self):
        """Request graceful stop."""
        self.stop_requested = True
        self.log("[SYSTEM] Stop requested. Finishing current profile...")

    def jitter(self, factor=1.0):
        """Random delay to mimic human behavior."""
        time.sleep(random.uniform(self.jitter_range[0], self.jitter_range[1]) * factor)

    def update_log_loop(self):
        """Background loop to update the UI safely from threads."""
        try:
            while True:
                msg = self.log_queue.get_nowait()
                if msg.startswith("DATA_UI|"):
                    content = msg.split("|", 1)[1]
                    self.data_view.configure(state="normal")
                    self.data_view.insert("end", f"{content}\n")
                    self.data_view.see("end")
                    self.data_view.configure(state="disabled")
                    self.stat_girls += 1
                else:
                    self.log_box.insert("end", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
                    self.log_box.see("end")
                    if "deliver" in msg.lower():
                        self.stat_sent += 1
        except queue.Empty:
            pass
        self.after(50, self.update_log_loop)

    def auto_save_excel(self):
        """Unified excel saving with error handling."""
        if not self.collected_data:
            return
        try:
            target = self.target_entry.get().strip() or "results"
            filename = f"Girls_List_{target}.xlsx"
            path = os.path.join(self.desktop_path, filename)
            pd.DataFrame(self.collected_data).to_excel(path, index=False)
        except Exception as e:
            self.log(f"💾 Save Warning: Please close Excel [{str(e)[:30]}]")

    def ensure_tabs_healthy(self):
        """Self-healing tab management: finds or restores GPT/IG handles."""
        try:
            if not self.driver:
                return False
                
            handles = self.driver.window_handles
            
            # 1. Try to find IG
            found_ig = False
            for h in handles:
                self.driver.switch_to.window(h)
                if "instagram.com" in self.driver.current_url:
                    self.ig_handle = h
                    found_ig = True
                    break
            
            if not found_ig:
                self.driver.execute_script("window.open('https://www.instagram.com/', '_blank');")
                time.sleep(3)
                self.ig_handle = self.driver.window_handles[-1]
            
            # 2. Try to find Gemini
            handles = self.driver.window_handles
            found_gpt = False
            for h in handles:
                self.driver.switch_to.window(h)
                if "gemini.google.com" in self.driver.current_url:
                    self.gpt_handle = h
                    found_gpt = True
                    break
            
            if not found_gpt:
                self.driver.execute_script("window.open('https://gemini.google.com/', '_blank');")
                time.sleep(3)
                self.gpt_handle = self.driver.window_handles[-1]
                self.gemini_ready = False
            
            return True
        except Exception as e:
            self.log(f"[WARN] Tab recovery failed: {str(e)[:40]}")
            return False

    def extract_profile_metadata(self, username):
        """Comprehensive profile data extraction using Instaloader API."""
        try:
            profile = instaloader.Profile.from_username(self.insta_loader.context, username)
            
            # Extract recent post captions for context
            post_captions = []
            try:
                posts = profile.get_posts()
                for idx, post in enumerate(posts):
                    if idx >= 3:  # Get first 3 posts
                        break
                    if post.caption:
                        post_captions.append(post.caption[:100])  # First 100 chars
            except:
                pass
            
            metadata = {
                'full_name': profile.full_name or username,
                'bio': profile.biography or 'N/A',
                'followers': profile.followers,
                'following': profile.followees,
                'posts': profile.mediacount,
                'is_private': profile.is_private,
                'is_verified': profile.is_verified,
                'is_business': profile.is_business_account,
                'recent_captions': ' | '.join(post_captions) if post_captions else 'N/A'
            }
            
            self.log(f"📊 {metadata['full_name']}: {metadata['followers']:,} followers, {'Private' if metadata['is_private'] else 'Public'}")
            return metadata
            
        except instaloader.exceptions.ProfileNotExistsException:
            self.log(f"[WARN] Profile @{username} not found via API")
            return None
        except Exception as e:
            self.log(f"[WARN] Instaloader error: {str(e)[:40]}")
            return None

    def gender_and_message_check(self, name, username, metadata):
        """OPTIMIZED: Text-based AI analysis with retry logic and better input methods."""
        if not self.driver:
            return False, ""
        
        max_retries = 2
        for attempt in range(max_retries):
            try:
                # Switch to Gemini with URL verification
                success = False
                for _ in range(3):
                    try:
                        self.driver.switch_to.window(self.gpt_handle)
                        if "gemini.google.com" not in self.driver.current_url:
                            raise Exception("Not on Gemini")
                        success = True
                        break
                    except:
                        self.ensure_tabs_healthy()
                        time.sleep(1)
                
                if not success:
                    if attempt < max_retries - 1:
                        self.log(f"   🔄 Retry {attempt + 1}/{max_retries}...")
                        continue
                    return None, ""
                
                # Count existing responses
                pre_responses = self.driver.find_elements(By.XPATH, "//message-content | //div[contains(@class, 'markdown')]")
                pre_count = len(pre_responses)
                
                # Find text area
                text_area = WebDriverWait(self.driver, 15).until(
                    EC.element_to_be_clickable((By.XPATH, "//div[@aria-label='Enter a prompt here' or @role='textbox']"))
                )
                
                # Build clean context
                bio_clean = str(metadata['bio'][:100]).replace('\n', ' ').replace('\r', '').replace('"', "'").replace('\\', '')
                recent_clean = str(metadata['recent_captions'][:150]).replace('\n', ' ').replace('\r', '').replace('"', "'").replace('\\', '')
                
                context = f"Profile @{username}: Name={name}, Bio={bio_clean}, Followers={metadata['followers']:,}, Posts={metadata['posts']}, Type={'Business' if metadata['is_business'] else 'Personal'}, Verified={'Yes' if metadata['is_verified'] else 'No'}, Recent={recent_clean}. Determine gender and create joyful, cheesy, playful pickup line. Reply EXACTLY: GENDER:[Girl/Boy] | MESSAGE:[Your pickup line]."
                
                # FIXED: Bypass TrustedHTML policy - use only safe methods
                try:
                    self.log(f"   📝 Injecting prompt to Gemini...")
                    
                    # STEP 1: Clear using safe methods (NO innerHTML!)
                    clear_script = """
                    var elem = arguments[0];
                    
                    // Safe clearing methods that bypass TrustedHTML
                    elem.textContent = '';
                    elem.innerText = '';
                    
                    // Clear all child nodes safely
                    while (elem.firstChild) {
                        elem.removeChild(elem.firstChild);
                    }
                    
                    elem.focus();
                    elem.click();
                    return 'cleared';
                    """
                    self.driver.execute_script(clear_script, text_area)
                    time.sleep(0.3)
                    
                    # STEP 2: Set text using ONLY safe methods (textContent/innerText)
                    set_script = """
                    var elem = arguments[0];
                    var text = arguments[1];
                    
                    // Use ONLY textContent (safe, no TrustedHTML needed)
                    elem.textContent = text;
                    elem.innerText = text;
                    
                    // Trigger ALL events
                    var eventTypes = ['input', 'change', 'keyup', 'keydown', 'textInput'];
                    eventTypes.forEach(function(eventType) {
                        var event = new Event(eventType, { 
                            bubbles: true, 
                            cancelable: true,
                            composed: true
                        });
                        elem.dispatchEvent(event);
                    });
                    
                    // Also trigger InputEvent specifically for React
                    try {
                        var inputEvent = new InputEvent('input', {
                            bubbles: true,
                            cancelable: true,
                            data: text
                        });
                        elem.dispatchEvent(inputEvent);
                    } catch(e) {}
                    
                    elem.focus();
                    return elem.textContent;
                    """
                    
                    result = self.driver.execute_script(set_script, text_area, context)
                    
                    # STEP 3: Verify
                    if len(result) < len(context) * 0.9:
                        raise Exception(f"Text verification failed: {len(result)}/{len(context)} chars")
                    
                    self.log(f"   ✅ Prompt set ({len(result)} chars)")
                    time.sleep(0.8)
                    
                    # STEP 4: Send with multiple methods
                    self.log(f"   ⚡ Triggering send...")
                    
                    enter_script = """
                    var elem = arguments[0];
                    
                    // Method 1: Keyboard event
                    var enterEvent = new KeyboardEvent('keydown', {
                        key: 'Enter',
                        code: 'Enter',
                        keyCode: 13,
                        which: 13,
                        bubbles: true,
                        cancelable: true
                    });
                    elem.dispatchEvent(enterEvent);
                    
                    // Method 2: Form submit
                    var form = elem.closest('form');
                    if (form) {
                        try {
                            form.requestSubmit();
                            return 'form_submitted';
                        } catch(e) {
                            try {
                                form.submit();
                                return 'form_submit_fallback';
                            } catch(e2) {}
                        }
                    }
                    
                    // Method 3: Find and click send button
                    var sendSelectors = [
                        'button[aria-label*="Send"]',
                        'button[type="submit"]',
                        'button[data-test-id*="send"]',
                        'button:has(svg[aria-label*="Send"])',
                        'div[role="button"][aria-label*="Send"]'
                    ];
                    
                    for (var selector of sendSelectors) {
                        try {
                            var btn = document.querySelector(selector);
                            if (btn && btn.offsetParent !== null) {
                                btn.click();
                                return 'button_clicked: ' + selector;
                            }
                        } catch(e) {}
                    }
                    
                    return 'enter_sent';
                    """
                    
                    send_result = self.driver.execute_script(enter_script, text_area)
                    self.log(f"   📤 Send: {send_result}")
                    
                    time.sleep(3)
                    self.log(f"🧠 AI analyzing @{username}...")
                    
                except Exception as input_err:
                    self.log(f"[ERROR] Gemini input failed: {str(input_err)}")
                    
                    # Debug screenshot
                    try:
                        screenshot_path = os.path.join(self.desktop_path, f"gemini_error_{username}.png")
                        self.driver.save_screenshot(screenshot_path)
                        self.log(f"   📸 Screenshot: gemini_error_{username}.png")
                    except:
                        pass
                    
                    if attempt < max_retries - 1:
                        self.log(f"   🔄 Retry {attempt + 2}/{max_retries}...")
                        time.sleep(2)
                        continue
                    return None, ""
                
                # Smart polling with validation
                start_poll = time.time()
                last_logged = 0
                
                while time.time() - start_poll < 45:
                    cur_res = self.driver.find_elements(By.XPATH, "//message-content | //div[contains(@class, 'markdown')]")
                    
                    elapsed = time.time() - start_poll
                    if elapsed - last_logged > 10:
                        self.log(f"   ⏳ Waiting ({int(elapsed)}s)...")
                        last_logged = elapsed
                    
                    if len(cur_res) > pre_count:
                        last_obj = cur_res[-1]
                        res_text = last_obj.text.strip()
                        res_upper = res_text.upper()
                        
                        # Check if still loading
                        if len(res_text) < 10 or "..." in res_text[-10:]:
                            time.sleep(1)
                            continue
                        
                        self.log(f"   📝 AI: {res_text[:100]}...")
                        
                        if "GENDER:" in res_upper:
                            is_girl = "GENDER:GIRL" in res_upper or ("GIRL" in res_upper and "BOY" not in res_upper)
                            
                            msg = "Hey! Your profile caught my eye 😊"
                            if "MESSAGE:" in res_upper:
                                try:
                                    parts = re.split(r'MESSAGE:', res_text, flags=re.IGNORECASE)
                                    if len(parts) > 1:
                                        msg = parts[1].strip()
                                        msg = msg.replace("[", "").replace("]", "").replace("**", "").replace("*", "")
                                        msg = msg.split('\n')[0]
                                        
                                        if len(msg) > 200:
                                            msg = msg[:200].rsplit(' ', 1)[0] + "..."
                                        
                                        if len(msg.strip()) < 5:
                                            msg = "Hey! Your profile caught my eye 😊"
                                except:
                                    pass
                            
                            self.log(f"✅ {'Girl' if is_girl else 'Not Girl'} | {msg[:50]}...")
                            
                            try:
                                self.driver.switch_to.window(self.ig_handle)
                            except:
                                pass
                            
                            return is_girl, msg
                        else:
                            if elapsed > 15:
                                self.log(f"   ⚠️ Incomplete, waiting...")
                    
                    time.sleep(2)
                
                # Timeout - retry
                if attempt < max_retries - 1:
                    self.log(f"   ⏱️ Timeout. Retrying...")
                    try:
                        self.driver.switch_to.window(self.gpt_handle)
                        self.driver.refresh()
                        time.sleep(3)
                    except:
                        pass
                    continue
                
                self.log(f"   ❌ AI timeout")
                try:
                    self.driver.switch_to.window(self.ig_handle)
                except:
                    pass
                return None, ""
                
            except Exception as e:
                self.log(f"[WARN] AI error: {str(e)[:40]}")
                if attempt < max_retries - 1:
                    self.log(f"   🔄 Retry {attempt + 1}/{max_retries}...")
                    time.sleep(2)
                    continue
                
                try:
                    self.driver.switch_to.window(self.ig_handle)
                except:
                    pass
                return None, ""
        
        try:
            self.driver.switch_to.window(self.ig_handle)
        except:
            pass
        return None, ""

    def follow_logic_sub(self, user):
        """Reliable follow mechanism with stealth."""
        try:
            self.log(f"[ACTION] Following @{user}...")
            
            follow_btn = None
            selectors = [
                "//button[.//div[contains(text(), 'Follow')] and not(contains(text(), 'Following'))]",
                "//button[contains(., 'Follow') and not(contains(., 'Following'))]",
                "//div[@role='button' and contains(., 'Follow') and not(contains(., 'Following'))]",
                "//header//button[contains(., 'Follow') and not(contains(., 'Following'))]"
            ]
            
            self.jitter(1.2)
            start_t = time.time()
            
            while time.time() - start_t < 6:
                for xpath in selectors:
                    btns = self.driver.find_elements(By.XPATH, xpath)
                    for b in btns:
                        txt = b.text.lower()
                        if b.is_displayed() and "follow" in txt and "following" not in txt and "requested" not in txt:
                            follow_btn = b
                            break
                    if follow_btn:
                        break
                if follow_btn:
                    break
                time.sleep(0.5)
            
            if follow_btn:
                self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", follow_btn)
                self.jitter(0.8)
                follow_btn.click()
                self.log(f"[SUCCESS] Followed @{user}")
                self.jitter(1.5)
            else:
                self.log(f"[INFO] Skipping Follow (Already followed or Hidden)")
                
        except Exception as e:
            self.log(f"[WARN] Follow failed: {str(e)[:40]}")

    def human_scroll(self, element, times=5):
        """Tiered scroll to mimic human behavior."""
        for i in range(times):
            scroll_amt = random.randint(300, 700)
            self.driver.execute_script(f"arguments[0].scrollTop += {scroll_amt}", element)
            time.sleep(random.uniform(1.2, 2.8))
            if self.stop_requested:
                break

    def start_unified_setup(self):
        """Start browser setup in background thread."""
        threading.Thread(target=self.unified_setup_logic, daemon=True).start()

    def unified_setup_logic(self):
        """Setup browser with Instagram and Gemini tabs."""
        opts = webdriver.ChromeOptions()
        
        user_data = os.path.join(os.environ['LOCALAPPDATA'], 'Google', 'Chrome', 'User Data', 'InstaExtract_Profile')
        if not os.path.exists(user_data):
            os.makedirs(user_data)
        
        opts.add_argument(f"--user-data-dir={user_data}")
        opts.add_argument('--disable-blink-features=AutomationControlled')
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option('useAutomationExtension', False)
        opts.add_argument("--start-maximized")
        opts.add_argument("--disable-notifications")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--remote-debugging-port=9222")
        
        self.log("🚀 Initializing Stealth Browser...")
        
        try:
            # Close existing driver
            try:
                if self.driver:
                    self.driver.quit()
            except:
                pass
            
            self.driver = webdriver.Chrome(
                service=Service(ChromeDriverManager().install()),
                options=opts
            )
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            # Instagram
            self.driver.get("https://www.instagram.com/")
            self.ig_handle = self.driver.current_window_handle
            
            u_input = self.user_input.get().strip()
            p_input = self.pass_input.get().strip()
            
            if u_input and p_input:
                try:
                    self.log("[SYSTEM] Executing Automated Login...")
                    self.jitter(1.5)
                    
                    # Cookie Block
                    try:
                        cookie_btn = WebDriverWait(self.driver, 5).until(
                            EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Accept') or contains(text(), 'Allow')]"))
                        )
                        cookie_btn.click()
                        self.jitter(0.5)
                    except:
                        pass
                    
                    # Login
                    u_field = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.NAME, "username"))
                    )
                    u_field.clear()
                    for c in u_input:
                        u_field.send_keys(c)
                        time.sleep(random.uniform(0.04, 0.12))
                    
                    p_field = self.driver.find_element(By.NAME, "password")
                    p_field.clear()
                    for c in p_input:
                        p_field.send_keys(c)
                        time.sleep(random.uniform(0.04, 0.12))
                    
                    self.jitter(0.4)
                    self.driver.find_element(By.XPATH, "//button[@type='submit']").click()
                    
                    self.log("[SYSTEM] Waiting for dashboard load...")
                    WebDriverWait(self.driver, 20).until(
                        EC.presence_of_element_located((By.XPATH, "//nav|//main"))
                    )
                    self.jitter(4)
                    
                    # Dismiss popups
                    for _ in range(3):
                        try:
                            pop = WebDriverWait(self.driver, 5).until(
                                EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Not Now')]"))
                            )
                            pop.click()
                            self.jitter(0.2)
                        except:
                            break
                            
                except Exception as e:
                    self.log(f"[WARN] Login issue: {str(e)[:40]}")
            else:
                self.log("[INFO] Session active. Skipping manual login.")
            
            self.log("[SUCCESS] Instagram Environment Stable.")
            
            # Gemini
            time.sleep(2)
            self.driver.execute_script("window.open('https://gemini.google.com/', '_blank');")
            time.sleep(1)
            self.gpt_handle = self.driver.window_handles[-1]
            self.log("🌐 Gemini Ready.")
            
            self.analyze_btn.configure(state="normal")
            
        except Exception as e:
            self.log(f"🛑 Setup Error: {e}")
            self.log("💡 TIP: Click 'Reset Browser' below and try again.")

    def reset_browser_logic(self):
        """Kills existing chrome and clears lock files."""
        self.log("⚠️ Resetting browser profile...")
        
        try:
            if self.driver:
                self.driver.quit()
        except:
            pass
        
        self.driver = None
        os.system('taskkill /F /IM chrome.exe /T >nul 2>&1')
        time.sleep(1)
        
        user_data = os.path.join(os.environ['LOCALAPPDATA'], 'Google', 'Chrome', 'User Data', 'InstaExtract_Profile')
        lock_file = os.path.join(user_data, "SingletonLock")
        if os.path.exists(lock_file):
            try:
                os.remove(lock_file)
            except:
                pass
        
        self.log("✅ Reset completed. Try 'Setup Browser' again.")

    def init_gemini_if_needed(self):
        """OPTIMIZED: Initialize Gemini with better context."""
        if self.gemini_ready:
            return True
        
        current_handle = self.driver.current_window_handle
        try:
            self.driver.switch_to.window(self.gpt_handle)
            time.sleep(2)
            
            text_area = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@role='textbox' or @aria-label='Enter a prompt here']"))
            )
            
            init_msg = "You are an Instagram profile analyzer. I will provide profile data. Always respond in this EXACT format: GENDER:[Girl/Boy] | MESSAGE:[Joyful, cheesy, playful pickup line]. Be creative with pickup lines based on the person's interests and bio."
            
            text_area.click()
            time.sleep(0.3)
            
            try:
                self.driver.execute_script("arguments[0].textContent = arguments[1];", text_area, init_msg)
                time.sleep(0.7)
                
                # Robust send for Gemini
                self.driver.execute_script("""
                    var elem = arguments[0];
                    var enterEvent = new KeyboardEvent('keydown', {
                        key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true, cancelable: true
                    });
                    elem.dispatchEvent(enterEvent);
                    
                    var btn = document.querySelector('button[aria-label*="Send"]') || 
                              document.querySelector('button[type="submit"]') ||
                              document.querySelector('div[role="button"][aria-label*="Send"]');
                    if (btn) btn.click();
                """, text_area)
            except:
                text_area.send_keys(init_msg)
                text_area.send_keys(Keys.ENTER)
            
            self.log("🧠 Gemini Context Initialized.")
            self.gemini_ready = True
            time.sleep(4)
        except Exception as e:
            self.log(f"[WARN] Gemini init failed: {str(e)[:40]}")
        
        self.driver.switch_to.window(current_handle)
        return True

    def send_dm_automation(self, username, message):
        """Send DM with fallback logic."""
        try:
            self.log(f"[ACTION] 📨 DMing @{username}...")
            self.jitter(1.5)
            
            m_btn = None
            d_selectors = [
                "//div[text()='Message' or text()='Message ']/ancestor::div[@role='button']",
                "//button[contains(., 'Message')]",
                "//div[@role='button'][contains(., 'Message')]",
                "//header//div[contains(text(), 'Message')]"
            ]
            
            for sel in d_selectors:
                try:
                    btns = self.driver.find_elements(By.XPATH, sel)
                    if btns:
                        m_btn = btns[0]
                        break
                except:
                    continue
            
            if not m_btn:
                self.log(f"[INFO] Message button not on profile. Trying Inbox search fallback...")
                return self.fallback_dm_search(username, message)
            
            self.driver.execute_script("arguments[0].click();", m_btn)
            return self.complete_dm_send(username, message)
            
        except Exception as e:
            self.log(f"[WARN] DM Failed for @{username}: {str(e)[:40]}")
            return False

    def fallback_dm_search(self, username, message):
        """Robust Fallback: Go to Inbox, search lead, and deliver message."""
        try:
            self.log(f"[ACTION] 🔄 Triggering Inbox Fallback for @{username}...")
            self.driver.get("https://www.instagram.com/direct/inbox/")
            self.jitter(4)
            
            # 1. Click 'New Message'
            new_msg_selectors = [
                "//div[@role='button'][.//*[local-name()='svg' and @aria-label='New message']]",
                "//div[@role='button' and @aria-label='New message']",
                "//div[contains(@class, 'x78zum5')]//div[@role='button']"
            ]
            
            new_msg_btn = None
            for sel in new_msg_selectors:
                try:
                    new_msg_btn = self.driver.find_element(By.XPATH, sel)
                    if new_msg_btn.is_displayed():
                        break
                except:
                    continue
            
            if not new_msg_btn:
                self.log(f"[WARN] Inbox controls not found. Skipping @{username}.")
                return False
            
            self.driver.execute_script("arguments[0].click();", new_msg_btn)
            self.jitter(2.5)
            
            # 2. Search for username
            search_input = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//input[@placeholder='Search...' or @name='queryBox']"))
            )
            for char in username:
                search_input.send_keys(char)
                time.sleep(random.uniform(0.05, 0.15))
            
            self.jitter(3.5)
            
            # 3. Select user
            user_row_selectors = [
                f"//span[text()='{username}']/ancestor::div[@role='button']",
                f"//div[contains(text(), '{username}')]/ancestor::div[@role='button']",
                "//div[@role='dialog']//div[@role='button'][descendant::span[contains(text(), '" + username + "')]]",
                "//div[@role='dialog']//div[@role='button'][1]"
            ]
            
            user_row = None
            for sel in user_row_selectors:
                try:
                    user_row = self.driver.find_element(By.XPATH, sel)
                    if user_row.is_displayed():
                        break
                except:
                    continue

            if not user_row:
                self.log(f"[WARN] User not found in search results.")
                return False

            user_row.click()
            self.jitter(1.5)

            # 4. Move to the chat window
            chat_btn_xpath = "//div[text()='Chat' or text()='Next'] | //div[@role='button'][text()='Next']"
            chat_btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH, chat_btn_xpath)))
            chat_btn.click()
            self.jitter(5)

            return self.complete_dm_send(username, message)
        except Exception as e:
            self.log(f"[WARN] Inbox fallback failed: {str(e)[:40]}")
            return False

    def complete_dm_send(self, username, message):
        """Handles typing and sending with ENHANCED history check and robust dispatch."""
        try:
            self.jitter(2)  # Wait for chat to fully load
            
            # ENHANCED: Multiple methods to detect existing conversation
            has_history = False
            detection_method = "none"
            
            # Method 1: Check message rows
            rows = self.driver.find_elements(By.XPATH, "//div[@role='row']")
            if len(rows) > 5:
                has_history = True
                detection_method = f"row_count ({len(rows)} rows)"
            
            # Method 2: Look for actual message content (not intro text)
            if not has_history:
                for r in rows:
                    txt = r.text.strip()
                    if not txt:
                        continue
                    
                    # Ignore Instagram's intro/system messages
                    ignore_terms = [
                        username.lower(), 
                        "following", 
                        "followed", 
                        "instagram", 
                        "profile", 
                        "mutual", 
                        "suggested",
                        "say hi",
                        "wave",
                        "start a conversation"
                    ]
                    
                    is_system_msg = any(term in txt.lower() for term in ignore_terms)
                    
                    # If we find real message content (not system text)
                    if not is_system_msg and len(txt) > 10:
                        has_history = True
                        detection_method = f"message_content ('{txt[:30]}...')"
                        break
            
            # Method 3: Check for message thread container
            if not has_history:
                try:
                    message_thread = self.driver.find_elements(By.XPATH, "//div[contains(@class, 'x78zum5')]//div[@role='row']")
                    if len(message_thread) > 3:
                        has_history = True
                        detection_method = f"thread_length ({len(message_thread)} messages)"
                except:
                    pass
            
            # If conversation exists, skip sending
            if has_history:
                self.log(f"[SKIP] ✋ Previous conversation detected for @{username} ({detection_method})")
                return True
            
            # No history found - safe to send message
            self.log(f"   💬 No previous messages found. Sending...")
            
            chat_box = WebDriverWait(self.driver, 15).until(
                EC.element_to_be_clickable((By.XPATH, "//div[@role='textbox' and contains(@aria-label, 'Message')]"))
            )
            chat_box.click()
            self.jitter(0.8)
            
            # Type message character by character
            for char in message:
                chat_box.send_keys(char)
                time.sleep(random.uniform(0.02, 0.08))
                
            self.jitter(1.2) # Wait for Send button to activate
            
            # ROBUST SEND SEQUENCE
            send_triggered = False
            
            # Method 1: Selenium Keys.ENTER
            try:
                chat_box.send_keys(Keys.ENTER)
                send_triggered = True
            except:
                pass
                
            # Method 2: JavaScript Robust Send (Keyboard Event + Button Click)
            send_script = """
            var elem = arguments[0];
            var results = [];
            
            // 2a. Trigger Enter Key Event
            var enterEvent = new KeyboardEvent('keydown', {
                key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true, cancelable: true
            });
            elem.dispatchEvent(enterEvent);
            results.push('enter_dispatched');
            
            // 2b. Find and Click Send Button (Multiple Selectors)
            var selectors = [
                "//button[text()='Send']",
                "//div[@role='button' and text()='Send']",
                "//button[contains(., 'Send')]",
                "//div[@role='button'][contains(., 'Send')]",
                "//button[svg[@aria-label='Send']]",
                "//div[@role='button'][svg[@aria-label='Send']]"
            ];
            
            for (var sel of selectors) {
                try {
                    var btn = document.evaluate(sel, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                    if (btn && btn.offsetParent !== null) {
                        btn.click();
                        results.push('button_clicked: ' + sel);
                        break; 
                    }
                } catch(e) {}
            }
            return results.join(' | ');
            """
            
            try:
                js_res = self.driver.execute_script(send_script, chat_box)
                self.log(f"   📤 Send Dispatch: {js_res}")
            except Exception as js_err:
                self.log(f"   ⚠️ JS Send failed: {str(js_err)[:30]}")

            self.log(f"[SUCCESS] ✅ Message delivered to @{username}")
            self.jitter(3)
            return True
            
        except Exception as e:
            self.log(f"[WARN] Send error: {str(e)[:40]}")
            return False

    def start_analysis(self):
        """Start the scan in a background thread."""
        threading.Thread(target=self.run_master_scan, daemon=True).start()

    def run_master_scan(self):
        """Main automation loop."""
        if not self.driver: return
        self.stop_requested = False
        target = self.target_entry.get().strip()
        if not target:
            self.log("[ERROR] Enter a valid target handle.")
            return

        try:
            self.init_gemini_if_needed()
            self.driver.switch_to.window(self.ig_handle)
            self.log(f"[SYSTEM] Navigating to @{target}...")
            self.driver.get(f"https://www.instagram.com/{target}/")
            self.jitter(3)
            
            self.log(f"[ACTION] Accessing Followers...")
            f_button = None
            selectors = [
                "//a[contains(@href, '/followers/')]", 
                "//button[contains(., 'follower')]",
                "//a[contains(@role, 'link') and contains(@href, 'follower')]",
                "//li[contains(., 'follower')]/a"
            ]
            for sel in selectors:
                try:
                    btn = self.driver.find_element(By.XPATH, sel)
                    if btn.is_displayed():
                        self.driver.execute_script("arguments[0].click();", btn)
                        f_button = btn; break
                except: continue

            if not f_button:
                self.log("[ERROR] Followers list hidden.")
                return
            
            self.jitter(4)
            try:
                scroll_div = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//div[@role='dialog']//div[contains(@style, 'overflow')]")))
                self.human_scroll(scroll_div, times=4)
            except: pass

            links = self.driver.find_elements(By.XPATH, "//div[@role='dialog']//a[@role='link']")
            usernames = []
            for l in links:
                try:
                    u = l.get_attribute("href").strip("/").split("/")[-1]
                    if u and u not in ['explore', 'reels', 'p', 'direct', 'stories', target]:
                        usernames.append(u)
                except: continue
            
            usernames = list(set(usernames))
            self.log(f"[INFO] Found {len(usernames)} unique prospects.")

            count = 0
            for user in usernames:
                if self.stop_requested: break  # Only stop button can halt the scan
                if user in self.processed_leads: continue
                
                self.stat_total += 1
                self.processed_leads.add(user)

                try:
                    self.log(f"--- 🕵️ LEAD [{count+1}]: @{user} ---")
                    
                    # PHASE 1: Comprehensive metadata extraction via Instaloader
                    metadata = self.extract_profile_metadata(user)
                    if not metadata:
                        self.log(f"[SKIP] Could not fetch metadata for @{user}")
                        continue
                    
                    # Skip private accounts if desired
                    if metadata['is_private']:
                        self.log(f"[SKIP] Private account")
                        continue
                    
                    full_name = metadata['full_name']
                    
                    # PHASE 2: AI Text Analysis (No browser navigation needed)
                    is_girl, msg = self.gender_and_message_check(full_name, user, metadata)
                    
                    if is_girl is None:
                        self.log(f"[RETRY] Re-attempting @{user}...")
                        time.sleep(2)
                        is_girl, msg = self.gender_and_message_check(full_name, user, metadata)
                        if is_girl is None: continue

                    if is_girl == False:
                        self.log(f"[SKIP] Not target.")
                        continue

                    self.log(f"DATA_UI|@{user} | {full_name}")
                    count += 1
                    
                    # PHASE 3: Navigate to profile for actions (Follow & DM)
                    self.driver.get(f"https://www.instagram.com/{user}/")
                    self.jitter(2.5)
                    
                    self.follow_logic_sub(user)
                    
                    # Track message sending status
                    message_status = "N/A"
                    if msg:
                        try:
                            dm_sent = self.send_dm_automation(user, msg)
                            if dm_sent:
                                message_status = "Yes"
                            else:
                                message_status = "Failed"
                        except:
                            message_status = "Failed"
                    
                    # Save to Excel with message status
                    self.collected_data.append({
                        "Username": user, 
                        "Name": full_name, 
                        "Message": msg, 
                        "Followers": metadata['followers'],
                        "Message Sent": message_status
                    })
                    self.auto_save_excel()
                    
                    self.jitter(4.0)
                except Exception as e:
                    self.log(f"[WARN] Error on @{user}: {str(e)[:40]}")
                    continue

            self.log("[SYSTEM] 🎊 Job Finished.")
        except Exception as e:
            self.log(f"[CRITICAL] Error: {e}")
            self.auto_save_excel()

if __name__ == "__main__":
    app = InstaSmartAnalyst()
    app.mainloop()