import pygame
import sys
import random
import time
# The new sound generation requires the numpy library.
# If you don't have it, install it with: pip install numpy
import numpy as np

# --- Constants ---
# These values are used throughout the game for configuration.
INITIAL_SCREEN_WIDTH = 800
INITIAL_SCREEN_HEIGHT = 600
BACKGROUND_COLOR = (20, 20, 40)      # Dark blue background
PLAYER_COLOR = (0, 200, 255)         # Bright cyan for the player
WORD_COLOR = (255, 255, 255)         # White for the words
TYPED_COLOR = (0, 255, 120)          # Green for typed text
LASER_COLOR = (255, 0, 100)          # Pink for the targeting laser
HEART_COLOR = (255, 0, 100)          # Pink for the life hearts
FONT_NAME = 'consolas'               # A clean, monospaced font
FONT_SIZE = 28
FPS = 60                             # Target frames per second

class Heart:
    """Represents a single life heart and its loss animation."""
    def __init__(self, x, y, size=15):
        # The heart's position on the screen
        self.x = x
        self.y = y
        # The original size of the heart
        self.base_size = size
        # The current scale of the heart, used for animation (1.0 is full size)
        self.scale = 1.0
        # A flag to check if the shrinking animation is active
        self.is_animating = False
        # How fast the heart shrinks
        self.animation_speed = 4.0

    def lose_life(self):
        """Starts the shrinking animation."""
        # Set the flag to true to begin the animation in the update loop
        self.is_animating = True

    def update(self):
        """Updates the animation state if it's running."""
        # If the animation has been triggered
        if self.is_animating:
            # Gradually decrease the scale, ensuring it doesn't go below 0
            self.scale = max(0, self.scale - 0.01 * self.animation_speed)
            # If the heart has fully shrunk, stop the animation
            if self.scale == 0:
                self.is_animating = False

    def draw(self, screen):
        """Draws the heart on the screen."""
        # Only draw if the heart is visible (scale is greater than 0)
        if self.scale > 0:
            # Calculate the current size based on the scale
            size = int(self.base_size * self.scale)
            # Don't draw if it's too small to see
            if size < 4: return

            # The heart shape is constructed from two circles and a polygon
            circle_radius = size // 2
            pygame.draw.circle(screen, HEART_COLOR, (self.x - circle_radius, self.y - size//3), circle_radius)
            pygame.draw.circle(screen, HEART_COLOR, (self.x + circle_radius, self.y - size//3), circle_radius)
            pygame.draw.polygon(screen, HEART_COLOR, [
                (self.x - size, self.y - size//3),
                (self.x + size, self.y - size//3),
                (self.x, self.y + size)
            ])


class Particle:
    """A single particle for the explosion animation."""
    def __init__(self, x, y, color_options):
        # The particle's starting position
        self.x = x
        self.y = y
        # Randomized horizontal and vertical velocity for a spray effect
        self.vx = random.uniform(-3, 3) # More horizontal spread
        self.vy = random.uniform(-4, 2) # More vertical spread
        # How long the particle will exist, in frames
        self.lifespan = random.randint(25, 60)
        # The color of the particle, chosen from a list of options
        self.color = random.choice(color_options)
        # The particle's radius shrinks as its lifespan decreases
        self.radius = self.lifespan / 5

    def update(self):
        """Move the particle and reduce its lifespan."""
        # Update position based on velocity
        self.x += self.vx
        self.y += self.vy
        # Apply a simple gravity effect
        self.vy += 0.1
        # Decrease lifespan each frame
        self.lifespan -= 1
        # Update radius based on remaining lifespan
        self.radius = max(0, self.lifespan / 6)
        # Return False when the particle's lifespan is over, so it can be removed
        return self.lifespan > 0

    def draw(self, screen):
        """Draw the particle on the screen."""
        # Only draw if the particle is visible
        if self.radius > 0:
            pygame.draw.circle(screen, self.color, (int(self.x), int(self.y)), int(self.radius))


class Word:
    """Represents a falling word in the game."""
    def __init__(self, text, x, y, speed):
        # The full text of the word
        self.text = text
        # The word's position on the screen
        self.x = x
        self.y = y
        # How fast the word falls
        self.speed = speed
        # The portion of the word that the player has correctly typed
        self.typed_part = ""

    def move(self, screen_height):
        """Move the word down the screen."""
        # Increase the y-coordinate by the word's speed
        self.y += self.speed
        # Return True if the word has moved off the bottom of the screen
        return self.y > screen_height

    def draw(self, screen, font):
        """Draw the word, making typed letters vanish."""
        # This creates the effect of letters disappearing as they are typed.
        typed_part_width = 0
        # Calculate the width of the part that's already typed
        if self.typed_part:
            typed_surface = font.render(self.typed_part, True, WORD_COLOR)
            typed_part_width = typed_surface.get_width()
        
        # Get the part of the word that still needs to be typed
        remaining_text = self.text[len(self.typed_part):]
        
        # Draw the remaining text, offset by the width of the typed part
        if remaining_text:
            remaining_surface = font.render(remaining_text, True, WORD_COLOR)
            screen.blit(remaining_surface, (self.x + typed_part_width, self.y))

    def get_laser_target_pos(self, font):
        """Gets the coordinate for the laser to point to (the next letter)."""
        # Calculate the width of the part of the word that has been typed
        typed_width = 0
        if self.typed_part:
            typed_width = font.render(self.typed_part, True, WORD_COLOR).get_width()

        # Get the remaining text
        remaining_text = self.text[len(self.typed_part):]
        # If the whole word is typed, target the center of the word
        if not remaining_text:
            full_surface = font.render(self.text, True, WORD_COLOR)
            return full_surface.get_rect(topleft=(self.x, self.y)).center

        # Otherwise, target the center of the *next* letter to be typed
        first_letter_surface = font.render(remaining_text[0], True, WORD_COLOR)
        target_x = self.x + typed_width + first_letter_surface.get_width() // 2
        target_y = self.y + first_letter_surface.get_height() // 2
        return (target_x, target_y)

    def get_rect(self, font):
        """Get the pygame.Rect object for the entire word."""
        # This is used for collision detection when spawning new words.
        surface = font.render(self.text, True, WORD_COLOR)
        return surface.get_rect(topleft=(self.x, self.y))

class Game:
    """Main game class that manages all game states, objects, and logic."""
    def __init__(self):
        # Initialize all Pygame modules
        pygame.init()
        # Initialize the sound mixer with specific settings for compatibility
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
        # Set up the main game window
        self.screen = pygame.display.set_mode((INITIAL_SCREEN_WIDTH, INITIAL_SCREEN_HEIGHT))
        pygame.display.set_caption("Typing Assasin")
        # Create a clock object to control the frame rate
        self.clock = pygame.time.Clock()
        # Set up the font for the game
        self.font = pygame.font.SysFont(FONT_NAME, FONT_SIZE)
        # Initialize game state variables
        self.game_state = "WELCOME"
        self.player_name = ""
        self.difficulty = "MEDIUM"
        self.selected_difficulty_index = 1 # Default to Medium
        self.selected_pause_index = 0
        self.home_icon_rect = None # For clickable home icon

        # A dictionary to hold the parameters for each difficulty level
        # The 'speed_increment' values have been increased for a steeper difficulty curve.
        self.difficulty_settings = {
            "EASY": {"lives": 7, "base_speed": 0.8, "speed_increment": 0.30, "base_spawn_rate": 2.8, "spawn_decrement": 0.12},
            "MEDIUM": {"lives": 5, "base_speed": 1.0, "speed_increment": 0.40, "base_spawn_rate": 2.5, "spawn_decrement": 0.15},
            "HARD": {"lives": 3, "base_speed": 1.2, "speed_increment": 0.50, "base_spawn_rate": 2.0, "spawn_decrement": 0.18}
        }

        # Load assets
        self.word_list = self.load_words("words.txt")
        self.type_sound = self.generate_sound(frequency=880, duration=0.05)
        self.explosion_sound = self.generate_explosion_sound(duration=0.4)
        self.mistake_sound = self.generate_sound(frequency=220, duration=0.1, wave_type='square')
        self.round_complete_sound = self.generate_sound(frequency=1200, duration=0.5)
        self.explosion_colors = [TYPED_COLOR, (255, 255, 0), (0, 255, 0)]
        # Set all game variables to their starting values
        self.reset_game()

    def generate_sound(self, frequency=440, duration=0.1, sample_rate=44100, wave_type='sine'):
        """Generates a sound wave programmatically using NumPy."""
        # Calculate the number of samples needed for the sound
        n_samples = int(sample_rate * duration)
        # Create a time array for the sound wave
        t = np.linspace(0., duration, n_samples, endpoint=False)
        # Generate the wave based on the specified type (sine or square)
        if wave_type == 'sine':
            wave = np.sin(2. * np.pi * frequency * t)
        elif wave_type == 'square':
            wave = np.sign(np.sin(2. * np.pi * frequency * t))
        else: # Default to sine
            wave = np.sin(2. * np.pi * frequency * t)
        # Apply a fade-out to prevent a clicking sound at the end
        fade_out = np.linspace(1., 0., n_samples)
        wave *= fade_out
        # Scale the wave to the 16-bit integer range for audio
        max_amplitude = 2**15 - 1
        audio = (wave * max_amplitude).astype(np.int16)
        # Create a stereo buffer by duplicating the mono channel
        buf = np.zeros((n_samples, 2), dtype=np.int16)
        buf[:, 0] = audio
        buf[:, 1] = audio
        # Create a Pygame Sound object from the NumPy array
        return pygame.sndarray.make_sound(buf)

    def generate_explosion_sound(self, duration=0.3, sample_rate=44100):
        """Generates a white noise explosion sound."""
        # Calculate the number of samples
        n_samples = int(sample_rate * duration)
        # Generate random noise
        noise = np.random.randint(-32768, 32767, size=n_samples, dtype=np.int16)
        # Apply a quadratic fade-out to make it sound like a burst
        fade_out = np.linspace(1.0, 0.0, n_samples)**2
        noise = (noise * fade_out).astype(np.int16)
        # Convert to stereo
        stereo_noise = np.column_stack((noise, noise))
        # Create the Pygame Sound object
        return pygame.sndarray.make_sound(stereo_noise)

    def load_words(self, filepath):
        """Loads words from a text file."""
        try:
            # Open the file and read each line into a list
            with open(filepath, 'r') as f:
                # Strip whitespace and convert to lowercase
                words = [line.strip().lower() for line in f if line.strip()]
            return words
        except FileNotFoundError:
            # If the file isn't found, print an error and return a default list
            print(f"Error: The file '{filepath}' was not found.")
            return ["python", "pygame", "galaxy", "laser", "keyboard", "space"]

    def create_explosion(self, x, y):
        """Creates a set of particles for an explosion effect."""
        # Generate 30 particles at the specified location
        for _ in range(30):
            self.particles.append(Particle(x, y, self.explosion_colors))

    def reset_game(self):
        """Resets all game-related variables to their initial state."""
        # Clear game objects
        self.words_on_screen = []
        self.particles = []
        self.active_word = None
        self.player_input = ""
        self.score = 0
        # If a player name exists, go to difficulty select, otherwise welcome screen
        self.game_state = "WELCOME" if not self.player_name else "SELECT_DIFFICULTY"
        
        # Reset game statistics
        self.total_words_typed = 0
        self.total_keys_pressed = 0
        self.correct_keys_pressed = 0
        
        # Set up parameters based on difficulty if the game is already started
        if self.game_state != "WELCOME":
            self.setup_game_parameters()

        # Reset round and start the first round if in playing state
        self.round_number = 0
        if self.game_state == "PLAYING":
             self.start_next_round()

    def setup_game_parameters(self):
        """Sets up lives and hearts based on the selected difficulty."""
        # Get the settings for the current difficulty
        diff_settings = self.difficulty_settings[self.difficulty]
        self.lives = diff_settings["lives"]
        # Create the heart objects for the UI
        self.hearts = []
        lives_label_surface = self.font.render("Lives:", True, WORD_COLOR)
        label_width = lives_label_surface.get_width()
        start_x = 15 + label_width + 20
        for i in range(self.lives):
            self.hearts.append(Heart(start_x + i * 40, 110))

    def start_next_round(self):
        """Initializes the parameters for the next round."""
        self.round_number += 1
        # Reset round-specific counters
        self.words_cleared_in_round = 0
        self.words_spawned_in_round = 0
        # Calculate the number of words for this round (increases with round number)
        self.words_for_current_round = 10 + (self.round_number - 1) * 2
        
        # Get the difficulty settings
        diff_settings = self.difficulty_settings[self.difficulty]
        # Increase word speed, capped at a maximum
        self.word_speed = min(4.5, diff_settings["base_speed"] + (self.round_number - 1) * diff_settings["speed_increment"])
        # Decrease spawn delay, capped at a minimum
        self.spawn_rate = max(0.5, diff_settings["base_spawn_rate"] - (self.round_number - 1) * diff_settings["spawn_decrement"])
        
        # Increase the number of words allowed on screen at once
        self.max_words_on_screen = min(12, 5 + self.round_number)

        # Start the round transition screen effect
        self.round_transition = True
        self.round_transition_end_time = time.time() + 3
        # Clear the screen of any leftover game objects
        self.words_on_screen.clear()
        self.particles.clear()
        self.active_word = None
        self.player_input = ""
        # Play a sound for completing a round (except for the first round)
        if self.round_number > 1:
            self.round_complete_sound.play()

    def get_new_word(self):
        """Get a new word, position it, and ensure it doesn't collide with existing words."""
        # Choose a random word from the list
        text = random.choice(self.word_list)
        word_surface = self.font.render(text, True, WORD_COLOR)
        
        # Try up to 15 times to find a non-colliding position
        for _ in range(15):
            # Pick a random x position
            x = random.randint(10, self.screen.get_width() - word_surface.get_width() - 10)
            y = -30 # Start just above the screen
            
            # Create a temporary rectangle for the new word, slightly inflated for spacing
            new_word_rect = word_surface.get_rect(topleft=(x, y))
            new_word_rect.inflate_ip(30, 40) 

            # Check for collisions with existing words
            is_colliding = False
            for existing_word in self.words_on_screen:
                if new_word_rect.colliderect(existing_word.get_rect(self.font)):
                    is_colliding = True
                    break
            
            # If no collision was found, create and return the new Word object
            if not is_colliding:
                speed = self.word_speed + random.uniform(-0.2, 0.2) # Add slight speed variation
                return Word(text, x, y, speed)
                
        # If no non-colliding position was found after 15 attempts, return None
        return None

    def run(self):
        """The main game loop that controls the flow of the game."""
        while True:
            # Call the appropriate method based on the current game state
            if self.game_state == "WELCOME":
                self.show_welcome_screen()
            elif self.game_state == "SELECT_DIFFICULTY":
                self.show_difficulty_screen()
            elif self.game_state == "PAUSED":
                self.show_pause_screen()
            elif self.game_state == "GAME_OVER":
                self.show_game_over_screen()
            else: # PLAYING state
                # Handle user input
                self.handle_events()
                # If in the round transition phase, show the transition screen
                if self.round_transition:
                    if time.time() > self.round_transition_end_time:
                        self.round_transition = False
                        self.word_spawn_timer = time.time()
                    self.draw_round_transition_screen()
                # Otherwise, run the main game logic
                else:
                    self.update_game_state()
                    self.draw_elements()
            # Control the frame rate
            self.clock.tick(FPS)

    def handle_events(self):
        """Handles all user input during gameplay."""
        for event in pygame.event.get():
            # Handle quitting the game
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            # Handle mouse clicks for UI buttons
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1: # Left mouse button
                    # Check if home icon was clicked during gameplay
                    if self.game_state == "PLAYING" and self.home_icon_rect and self.home_icon_rect.collidepoint(event.pos):
                        self.game_state = "PAUSED"
            # Handle key presses
            elif event.type == pygame.KEYDOWN:
                # Pause the game on Escape key
                if event.key == pygame.K_ESCAPE:
                    if self.game_state == "PLAYING":
                        self.game_state = "PAUSED"
                # Process typing input if not in a round transition
                elif not self.round_transition:
                       self.process_keypress(event.key, event.unicode)

    def process_keypress(self, key, unicode_char):
        """Processes a single key press from the player for typing words."""
        # Ignore non-alphabetic characters
        if not unicode_char.isalpha():
            return
        
        self.total_keys_pressed += 1
        char = unicode_char.lower()

        # If a word is already being targeted
        if self.active_word:
            potential_input = self.player_input + char
            # Check if the typed sequence matches the start of the active word
            if self.active_word.text.startswith(potential_input):
                # Correct key press
                self.correct_keys_pressed += 1
                self.player_input = potential_input
                self.active_word.typed_part = self.player_input
                self.type_sound.play()
                # Check if the word is fully typed
                if self.player_input == self.active_word.text:
                    self.score += len(self.active_word.text)
                    self.total_words_typed += 1
                    word_rect = self.active_word.get_rect(self.font)
                    self.explosion_sound.play()
                    self.create_explosion(*word_rect.center)
                    self.words_on_screen.remove(self.active_word)
                    # Reset for the next word
                    self.active_word = None
                    self.player_input = ""
                    self.words_cleared_in_round += 1
            else:
                # Incorrect key press
                self.mistake_sound.play()
        # If no word is being targeted, try to find a new one
        else:
            # Check all words on screen
            for word in self.words_on_screen:
                # If a word starts with the typed character, make it the active word
                if word.text.startswith(char):
                    self.correct_keys_pressed += 1
                    self.active_word = word
                    self.player_input = char
                    self.active_word.typed_part = self.player_input
                    self.type_sound.play()
                    break # Stop searching once a target is found

    def update_game_state(self):
        """Update positions, check for collisions, spawn new words."""
        # Spawn new words if conditions are met
        if (self.words_spawned_in_round < self.words_for_current_round and
                time.time() - self.word_spawn_timer > self.spawn_rate and
                len(self.words_on_screen) < self.max_words_on_screen):
            new_word = self.get_new_word()
            if new_word:
                self.words_on_screen.append(new_word)
                self.words_spawned_in_round += 1
            self.word_spawn_timer = time.time()

        # Move words and check if they've gone off-screen
        screen_h = self.screen.get_height()
        for word in list(self.words_on_screen): # Iterate over a copy
            if word.move(screen_h):
                self.words_on_screen.remove(word)
                # Lose a life
                if self.lives > 0:
                    self.lives -= 1
                    # Trigger the animation on the correct heart
                    if self.lives < len(self.hearts):
                        self.hearts[self.lives].lose_life()
                # If the missed word was the active one, reset typing
                if word is self.active_word:
                    self.active_word = None
                    self.player_input = ""
                # Check for game over
                if self.lives <= 0:
                    self.game_state = "GAME_OVER"
        # Update all active particles
        self.particles = [p for p in self.particles if p.update()]

        # Check for round completion
        if self.words_spawned_in_round >= self.words_for_current_round and not self.words_on_screen and not self.particles:
            if self.lives > 0: # Don't start next round if the game is over
                self.start_next_round()

    def draw_home_icon(self, screen):
        """Draws a clickable home icon in the top-left corner."""
        # Define the clickable rectangle for the icon
        icon_rect = pygame.Rect(15, 15, 30, 30)
        self.home_icon_rect = icon_rect

        # Points for the house shape (roof and base)
        roof_points = [
            (icon_rect.left, icon_rect.centery),
            (icon_rect.centerx, icon_rect.top),
            (icon_rect.right, icon_rect.centery)
        ]
        base_points = [
            (icon_rect.left + 5, icon_rect.centery),
            (icon_rect.right - 5, icon_rect.centery),
            (icon_rect.right - 5, icon_rect.bottom),
            (icon_rect.left + 5, icon_rect.bottom)
        ]
        # Draw the two polygons that make up the home icon
        pygame.draw.polygon(screen, PLAYER_COLOR, roof_points)
        pygame.draw.polygon(screen, PLAYER_COLOR, base_points)

    def draw_elements(self):
        """Draws all the main gameplay elements to the screen."""
        # Clear the screen with the background color
        self.screen.fill(BACKGROUND_COLOR)
        screen_w = self.screen.get_width()
        screen_h = self.screen.get_height()

        # Draw the new home icon
        self.draw_home_icon(self.screen)

        # Draw the player's ship at the bottom center
        player_pos = (screen_w // 2, screen_h - 30)
        pygame.draw.polygon(self.screen, PLAYER_COLOR, [
            (player_pos[0], player_pos[1] - 20),
            (player_pos[0] - 20, player_pos[1] + 10),
            (player_pos[0] + 20, player_pos[1] + 10)
        ])
        
        # Draw all particles and words
        for p in self.particles:
            p.draw(self.screen)
        for word in self.words_on_screen:
            word.draw(self.screen, self.font)

        # Draw the laser from the player to the active word
        if self.active_word:
            start_pos = (player_pos[0], player_pos[1] - 20)
            end_pos = self.active_word.get_laser_target_pos(self.font)
            pygame.draw.line(self.screen, LASER_COLOR, start_pos, end_pos, 2)

        # --- Draw UI Elements ---
        # Adjusted Y-positions to make space for the top bar
        score_text = self.font.render(f"Score: {self.score}", True, WORD_COLOR)
        self.screen.blit(score_text, (15, 60))
        
        lives_label = self.font.render("Lives:", True, WORD_COLOR)
        self.screen.blit(lives_label, (15, 100))

        # Update and draw each heart
        for heart in self.hearts:
            heart.update()
            heart.draw(self.screen)
        
        # Draw the player's name in the top right
        player_name_text = self.font.render(self.player_name, True, PLAYER_COLOR)
        name_rect = player_name_text.get_rect(topright=(screen_w - 15, 15))
        self.screen.blit(player_name_text, name_rect)

        # Draw the round progress in the top center
        round_progress_text = f"Round {self.round_number}: {self.words_cleared_in_round} / {self.words_for_current_round}"
        round_surface = self.font.render(round_progress_text, True, WORD_COLOR)
        round_rect = round_surface.get_rect(centerx=screen_w / 2, top=15)
        self.screen.blit(round_surface, round_rect)

        # Draw the current player input at the bottom
        input_surface = self.font.render(self.player_input, True, TYPED_COLOR)
        input_rect = input_surface.get_rect(center=(screen_w / 2, screen_h - 70))
        self.screen.blit(input_surface, input_rect)
        
        # Update the entire display
        pygame.display.flip()
    
    def draw_round_transition_screen(self):
        """Displays the 'Round X' message between rounds."""
        self.screen.fill(BACKGROUND_COLOR)
        large_font = pygame.font.SysFont(FONT_NAME, 72)
        round_text = large_font.render(f"Round {self.round_number}", True, PLAYER_COLOR)
        round_rect = round_text.get_rect(center=(self.screen.get_width() / 2, self.screen.get_height() / 2))
        self.screen.blit(round_text, round_rect)
        pygame.display.flip()
        
    def show_welcome_screen(self):
        """Displays the welcome screen and handles name input."""
        # Set up fonts for this screen
        large_font = pygame.font.SysFont(FONT_NAME, 60)
        small_font = pygame.font.SysFont(FONT_NAME, 36)
        # Create text surfaces
        title_text = large_font.render("Typing Assasin", True, PLAYER_COLOR)
        prompt_text = small_font.render("Enter your name and press Enter:", True, WORD_COLOR)
        # Position the text
        title_rect = title_text.get_rect(center=(INITIAL_SCREEN_WIDTH / 2, INITIAL_SCREEN_HEIGHT / 2 - 80))
        prompt_rect = prompt_text.get_rect(center=(INITIAL_SCREEN_WIDTH / 2, INITIAL_SCREEN_HEIGHT / 2))

        # This screen has its own event loop
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                # On Enter, proceed if a name has been typed
                if event.key == pygame.K_RETURN and self.player_name:
                    self.game_state = "SELECT_DIFFICULTY"
                # Handle backspace
                elif event.key == pygame.K_BACKSPACE:
                    self.player_name = self.player_name[:-1]
                # Add typed character to the name
                else:
                    self.player_name += event.unicode
        
        # Draw the screen elements
        self.screen.fill(BACKGROUND_COLOR)
        self.screen.blit(title_text, title_rect)
        self.screen.blit(prompt_text, prompt_rect)
        # Draw the current name input
        name_surface = small_font.render(self.player_name, True, TYPED_COLOR)
        name_rect = name_surface.get_rect(center=(INITIAL_SCREEN_WIDTH / 2, INITIAL_SCREEN_HEIGHT / 2 + 50))
        self.screen.blit(name_surface, name_rect)
        pygame.display.flip()

    def show_difficulty_screen(self):
        """Displays the difficulty selection menu."""
        # Set up fonts
        large_font = pygame.font.SysFont(FONT_NAME, 60)
        medium_font = pygame.font.SysFont(FONT_NAME, 48)
        
        # Create and position title text
        title_text = large_font.render("Select Difficulty", True, PLAYER_COLOR)
        title_rect = title_text.get_rect(center=(INITIAL_SCREEN_WIDTH / 2, INITIAL_SCREEN_HEIGHT / 2 - 100))
        
        options = ["EASY", "MEDIUM", "HARD"]
        
        # Event loop for this screen
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                # Navigate options with arrow keys
                if event.key == pygame.K_UP:
                    self.selected_difficulty_index = (self.selected_difficulty_index - 1) % len(options)
                elif event.key == pygame.K_DOWN:
                    self.selected_difficulty_index = (self.selected_difficulty_index + 1) % len(options)
                # On Enter, set the difficulty and start the game
                elif event.key == pygame.K_RETURN:
                    self.difficulty = options[self.selected_difficulty_index]
                    self.setup_game_parameters()
                    # Switch to fullscreen mode for gameplay
                    self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
                    self.game_state = "PLAYING"
                    self.start_next_round()

        # Draw the screen elements
        self.screen.fill(BACKGROUND_COLOR)
        self.screen.blit(title_text, title_rect)

        # Draw the difficulty options, highlighting the selected one
        for i, option in enumerate(options):
            color = TYPED_COLOR if i == self.selected_difficulty_index else WORD_COLOR
            option_text = medium_font.render(option, True, color)
            option_rect = option_text.get_rect(center=(INITIAL_SCREEN_WIDTH / 2, INITIAL_SCREEN_HEIGHT / 2 + i * 60))
            
            # Draw an arrow next to the currently selected option
            if i == self.selected_difficulty_index:
                arrow_points = [
                    (option_rect.left - 40, option_rect.centery),
                    (option_rect.left - 20, option_rect.centery - 10),
                    (option_rect.left - 20, option_rect.centery + 10)
                ]
                pygame.draw.polygon(self.screen, TYPED_COLOR, arrow_points)

            self.screen.blit(option_text, option_rect)

        pygame.display.flip()

    def show_pause_screen(self):
        """Displays the pause menu and handles user input."""
        # Create a semi-transparent overlay to dim the background
        overlay = pygame.Surface((self.screen.get_width(), self.screen.get_height()), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))

        # Set up fonts
        title_font = pygame.font.SysFont(FONT_NAME, 80, bold=True)
        option_font = pygame.font.SysFont(FONT_NAME, 48)
        
        # Create and position title
        title_text = title_font.render("PAUSED", True, PLAYER_COLOR)
        title_rect = title_text.get_rect(center=(self.screen.get_width() / 2, self.screen.get_height() / 2 - 100))

        options = ["Resume", "Restart", "Main Menu"]
        
        # This screen has its own blocking loop
        paused = True
        while paused:
            # Event handling for the pause menu
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.KEYDOWN:
                    # Resume on Escape
                    if event.key == pygame.K_ESCAPE:
                        self.game_state = "PLAYING"
                        paused = False
                    # Navigate with arrow keys
                    elif event.key == pygame.K_UP:
                        self.selected_pause_index = (self.selected_pause_index - 1) % len(options)
                    elif event.key == pygame.K_DOWN:
                        self.selected_pause_index = (self.selected_pause_index + 1) % len(options)
                    # Handle selection on Enter
                    elif event.key == pygame.K_RETURN:
                        if self.selected_pause_index == 0:  # Resume
                            self.game_state = "PLAYING"
                            paused = False
                        elif self.selected_pause_index == 1:  # Restart
                            # Reset all game progress and start over
                            self.words_on_screen, self.particles, self.active_word, self.player_input = [], [], None, ""
                            self.score, self.total_words_typed, self.total_keys_pressed, self.correct_keys_pressed = 0, 0, 0, 0
                            self.setup_game_parameters()
                            self.round_number = 0
                            self.start_next_round()
                            self.game_state = "PLAYING"
                            paused = False
                        elif self.selected_pause_index == 2:  # Main Menu
                            # Return to the initial windowed mode and reset the game
                            self.screen = pygame.display.set_mode((INITIAL_SCREEN_WIDTH, INITIAL_SCREEN_HEIGHT))
                            self.player_name = ""
                            self.reset_game()
                            paused = False

            # Redraw the menu each frame to show selection changes
            self.screen.blit(overlay, (0,0))
            self.screen.blit(title_text, title_rect)
            for i, option in enumerate(options):
                color = TYPED_COLOR if i == self.selected_pause_index else WORD_COLOR
                option_text = option_font.render(option, True, color)
                option_rect = option_text.get_rect(center=(self.screen.get_width() / 2, self.screen.get_height() / 2 + i * 60))
                
                # Draw an arrow next to the currently selected option
                if i == self.selected_pause_index:
                    arrow_points = [
                        (option_rect.left - 40, option_rect.centery),
                        (option_rect.left - 20, option_rect.centery - 10),
                        (option_rect.left - 20, option_rect.centery + 10)
                    ]
                    pygame.draw.polygon(self.screen, TYPED_COLOR, arrow_points)

                self.screen.blit(option_text, option_rect)
            
            pygame.display.flip()
            # Run this loop at a lower frame rate as it's a static menu
            self.clock.tick(15)

    def show_game_over_screen(self):
        """Display the game over screen with professional stats."""
        # Set up fonts of various sizes for the stats panel
        title_font = pygame.font.SysFont(FONT_NAME, 80, bold=True)
        header_font = pygame.font.SysFont(FONT_NAME, 48)
        stat_font = pygame.font.SysFont(FONT_NAME, 36)
        restart_font = pygame.font.SysFont(FONT_NAME, 32)
        
        screen_w = self.screen.get_width()
        screen_h = self.screen.get_height()

        # Calculate final accuracy
        if self.total_keys_pressed > 0:
            accuracy = (self.correct_keys_pressed / self.total_keys_pressed) * 100
        else:
            accuracy = 0.0

        # Create all the text surfaces needed for the panel
        texts = {
            "title": title_font.render("GAME OVER", True, (255, 0, 0)),
            "player": header_font.render(self.player_name, True, PLAYER_COLOR),
            "score_h": stat_font.render("Final Score:", True, WORD_COLOR),
            "score_v": stat_font.render(f"{self.score}", True, TYPED_COLOR),
            "round_h": stat_font.render("Highest Round:", True, WORD_COLOR),
            "round_v": stat_font.render(f"{self.round_number}", True, TYPED_COLOR),
            "words_h": stat_font.render("Words Typed:", True, WORD_COLOR),
            "words_v": stat_font.render(f"{self.total_words_typed}", True, TYPED_COLOR),
            "acc_h": stat_font.render("Accuracy:", True, WORD_COLOR),
            "acc_v": stat_font.render(f"{accuracy:.1f}%", True, TYPED_COLOR),
            "restart": restart_font.render("Press ENTER to play again", True, WORD_COLOR)
        }
        
        # Create a rectangle for the stats panel
        panel_rect = pygame.Rect(0, 0, 550, 480)
        panel_rect.center = (screen_w / 2, screen_h / 2)
        
        # --- Draw the Panel ---
        self.screen.fill(BACKGROUND_COLOR)
        # Draw the panel background and border
        pygame.draw.rect(self.screen, (30, 30, 60), panel_rect, border_radius=15)
        pygame.draw.rect(self.screen, PLAYER_COLOR, panel_rect, width=3, border_radius=15)

        # Position and draw each piece of text onto the panel
        y_pos = panel_rect.top + 30
        self.screen.blit(texts["title"], texts["title"].get_rect(centerx=panel_rect.centerx, y=y_pos))
        y_pos += 80
        self.screen.blit(texts["player"], texts["player"].get_rect(centerx=panel_rect.centerx, y=y_pos))
        y_pos += 80

        # Align stat headers to the left and values to the right for a clean look
        header_x = panel_rect.left + 50
        value_x = panel_rect.right - 50

        self.screen.blit(texts["score_h"], texts["score_h"].get_rect(left=header_x, y=y_pos))
        self.screen.blit(texts["score_v"], texts["score_v"].get_rect(right=value_x, y=y_pos))
        y_pos += 50
        self.screen.blit(texts["round_h"], texts["round_h"].get_rect(left=header_x, y=y_pos))
        self.screen.blit(texts["round_v"], texts["round_v"].get_rect(right=value_x, y=y_pos))
        y_pos += 50
        self.screen.blit(texts["words_h"], texts["words_h"].get_rect(left=header_x, y=y_pos))
        self.screen.blit(texts["words_v"], texts["words_v"].get_rect(right=value_x, y=y_pos))
        y_pos += 50
        self.screen.blit(texts["acc_h"], texts["acc_h"].get_rect(left=header_x, y=y_pos))
        self.screen.blit(texts["acc_v"], texts["acc_v"].get_rect(right=value_x, y=y_pos))
        
        # Draw the replay prompt at the bottom of the panel
        self.screen.blit(texts["restart"], texts["restart"].get_rect(centerx=panel_rect.centerx, bottom=panel_rect.bottom - 20))
        pygame.display.flip()

        # This screen also has its own blocking loop to wait for input
        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                # On Enter, reset the game and exit the loop
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    self.reset_game()
                    waiting = False

# --- Script Entry Point ---
# This block runs only when the script is executed directly
if __name__ == '__main__':
    # Create an instance of the Game class
    game = Game()
    # Start the main game loop
    game.run()

