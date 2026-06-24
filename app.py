import streamlit as st
import random
from logic_utils import check_guess, parse_guess

st.title("🎮 Game Glitch Investigator: Guessing Game")

if "secret_number" not in st.session_state:
    st.session_state.secret_number = random.randint(1, 100)
if "attempts" not in st.session_state:
    st.session_state.attempts = 0
if "game_over" not in st.session_state:
    st.session_state.game_over = False

MAX_ATTEMPTS = 5

if not st.session_state.game_over:
    user_input = st.text_input("Enter your guess (1-100):", key="guess_input")
    
    if st.button("Submit Guess"):
        guess = parse_guess(user_input)
        
        if guess == -1:
            st.error("Please enter a valid whole number!")
        else:
            st.session_state.attempts += 1
            hint = check_guess(guess, st.session_state.secret_number)
            
            if hint == "Correct":
                st.success(f"🎉 Correct! You won in {st.session_state.attempts} attempts!")
                st.session_state.game_over = True
            else:
                st.info(f"Hint: {hint}")
                
            if st.session_state.attempts >= MAX_ATTEMPTS and hint != "Correct":
                st.error(f"❌ Game Over! You've run out of attempts. The number was {st.session_state.secret_number}.")
                st.session_state.game_over = True
else:
    if st.button("Play Again"):
        st.session_state.secret_number = random.randint(1, 100)
        st.session_state.attempts = 0
        st.session_state.game_over = False
        st.rerun()
