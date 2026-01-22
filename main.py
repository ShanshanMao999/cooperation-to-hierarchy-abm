# ===== imports (stdlib → third-party) =====
# --- Standard library ---
import argparse
import csv
import datetime
import math
import os
import random
import sys
import time

# --- Third-party ---
import numpy as np
import pandas as pd
from scipy.stats import kendalltau

import matplotlib
# Use a headless backend when there is no display environment (set before importing pyplot).
if os.environ.get("DISPLAY", "") == "":
    matplotlib.use("Agg")
import matplotlib.pyplot as plt

import pygame
# =========================================

# Unified image style
plt.rcParams.update({
    "font.family": "Arial",
    "axes.titlesize": 20,
    "axes.labelsize": 18,
    "xtick.labelsize": 13,
    "ytick.labelsize": 13,
})

# ===== CLI + unified random seed (must precede any random call & pygame.init) =====
def _set_all_seeds(py_seed: int, np_seed: int):
    os.environ["PYTHONHASHSEED"] = str(py_seed)
    random.seed(py_seed)
    np.random.seed(np_seed)

def _seed_pair(combo_id: int, replicate_id: int, master: int = 20251023):
    ss = np.random.SeedSequence([int(master), int(combo_id), int(replicate_id)])
    s1, s2 = ss.generate_state(2)
    return int(s1), int(s2)

parser = argparse.ArgumentParser()
parser.add_argument("--combo", type=int, default=0, help="Combination number 1..16")
parser.add_argument("--rep",   type=int, default=0, help="Duplicate number 1..30")
parser.add_argument("--out",   type=str, default=None, help="Output directory")
parser.add_argument("--headless", action="store_true", help="Windowless rendering to save video memory/CPU")
parser.add_argument("--draw_interval", type=int, default=10,
                    help="Render once every N frames (default 10, the higher the value, the more economical).")
parser.add_argument("--max_time", type=int, default=30000,
                    help="Maximum simulation time steps (default 30000)")

args, _ = parser.parse_known_args()

# Set the seed (replacing the original random.seed(0)/np.random.seed(0))
_py_seed, _np_seed = _seed_pair(args.combo, args.rep)
_set_all_seeds(_py_seed, _np_seed)

# Optional: Windowless rendering (the variable needs to be set before pygame.init())
if args.headless:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
# ===== /seeding ===============================================================

# 现在再初始化 pygame
pygame.init()

# Define constants and global variables
# Setting FPS
clock = pygame.time.Clock()  # Create a clock object to control the frame rate

# There is the visual simulation of ABM
# Set the window size
screen_width = 1100
screen_height = 850
font = pygame.font.Font(None, 24)
# Set the background color and all_agent color
bg_color = (255, 255, 255)  # white
state_color = {
    "idle": (200, 200, 255),  # Light blue: represents the idle state (inactive, resting)
    "moving_to_village": (150, 150, 200),  # Muted purple/blue-gray: agent is heading to the village
    "reproducing": (100, 150, 200),  # Soft blue: agent is engaged in reproduction behavior
    "initiating_cooperation": (255, 133, 51),  # Orange: agent is trying to initiate cooperation with others
    "move_to_cooperation": (255, 163, 102),  # Light orange: agent is walking toward a cooperation target
    "cooperation": (255, 194, 153),  # Peach: agent is currently cooperating
    "dead": (255, 255, 255),  # White: agent is dead and inactive
    "pause": (174, 174, 174),  # Grey: agent is paused (e.g., due to simulation pause or debugging)
}

food_border_color = (255, 0, 0)  # red
locked_food_color = (255, 100, 100)  # deep red
# Initialize lambda_value in the global scope
villages = [(250, 200, 80), (250, 700, 80), (550, 425, 100), (800, 200, 80), (800, 700, 80)]
# Circle parameters of the village: (x, y, radius)
# Rectangular parameters of the final_ area: (x, y, width, height)
# Define the rectangular data of the food area (x, y, width, height)


# Create window
# Display mode using double buffering and vertical sync
screen = pygame.display.set_mode((screen_width, screen_height), pygame.DOUBLEBUF | pygame.HWSURFACE)
# Set the window title
pygame.display.set_caption("Multi_agents Simulation")
# global data
# Define three stacks to represent agents in different villages
epsilon = 1e-4
village_agents = []
active_agents = []  # Define the global all_agent list
lambda_value = 0
num_agent_alive = 0
num_agent = 0
paused_agents = []
locked_foods = []
all_foods = locked_foods
total_energy = sum(item.energy for item in all_foods)


def calculate_total_energy():
    return sum(item.energy for item in locked_foods)


def monitor_locked_foods():
    """Monitor all locked_food where is_locked is True and store them in a list"""
    monitor_food = [food for food in locked_foods if food.is_locked]
    return monitor_food


# Calculate the value of lambda
def update_active_agents():
    """
    Update the global variable active_agents to get all Agent instances in the alive state.
    """
    global active_agents  # Declare and use global variables active_agents
    global num_agent_alive  # Declare and use global variables num_agent_alive
    active_agents = [active_agent for active_agent in Agent.all_agents if active_agent.alive]
    num_agent_alive = len(active_agents)


def update_lambda_value():
    global lambda_value
    global active_agents  # Using the global variable active_agents
    global num_agent_alive  # Using the global variable num_agent_alive

    # Calculate the lambda value based on the number of active agents
    theta = 0.01
    beta1 = 0.5
    beta2 = 0.5
    envir_capacity = 150
    # Assumed value Age_rate and Estrus_rate, these values should be determined based on the specifics of your model
    # Age_rate = random.uniform(0, 1) # Example value
    # Estrus_rate = random.uniform(0, 1) # Example value
    age_rate = 0.1
    estrus_rate = 0.1
    # Calculate the fertility factor Fertility_F
    fertility_f = 1 / (1 + np.exp(-(theta + beta1 * age_rate + beta2 * estrus_rate)))
    lambda_value = fertility_f * (1 - num_agent_alive / envir_capacity)
    lambda_value = max(0, lambda_value)


# Check if a point is inside any village area
def is_in_village(fx, fy):
    for village_area in villages:
        vx, vy, radius = village_area
        if (fx - vx) ** 2 + (fy - vy) ** 2 <= radius ** 2:
            return True
    return False


def generate_food(num_food):
    global locked_foods
    max_attempts = 1000  # Prevent infinite loops due to overcrowding of the screen area
    margin_x, margin_y = screen_width // 8, screen_height // 8
    generated_count = 0  # The number of successfully generated foods

    for _ in range(max_attempts):
        food_x = random.randint(margin_x, screen_width - margin_x)
        food_y = random.randint(margin_y, screen_height - margin_y)

        if not is_in_village(food_x, food_y):  # Ensure food spawns outside of villages
            new_food = Food(food_x, food_y, "locked")
            locked_foods.append(new_food)
            Food.update_total_energy()  # Update total energy
            generated_count += 1

            # Check if the target number has been reached
            if generated_count >= num_food:
                break
    else:
        print(f"Failed to generate {num_food} food items outside village areas after maximum attempts.")


def random_death_with_priority():
    """
    Execute random death based on calculated priority scores:
    - Agents with extreme ages (age > 40 or age < 3) are more likely to die.
    - Agents with low energy (< 3) are more likely to die.
    - Agents with lower capability ranks are more likely to die.
    """
    if not Agent.all_agents:
        print("[Info] No agents available for random death.")
        return

    # Filter agents with state IDLE
    idle_agents = [ag for ag in Agent.all_agents if ag.alive and ag.state == AgentState.IDLE]
    if not idle_agents:
        print("[Info] No IDLE agents available for random death.")
        return

    # Calculate death priority score for each agent
    scores = []

    # Sort agents by capability in descending order 
    sorted_by_capability = sorted(idle_agents, key=lambda ag: ag.capability, reverse=True)

    for ag in idle_agents:
        # Calculate normalized factors
        if ag.age < 2:
            age_factor = 0.5
        elif ag.age > 40:
            age_factor = 2 + (ag.age - 40) // 10  
        else:
            age_factor = 0
        energy_factor = (3 - ag.energy) if ag.energy < 3 else 0
        capability_rank = sorted_by_capability.index(ag) + 1  # Rank based on descending order of capability
        capability_factor = capability_rank / len(idle_agents)  

        # Composite score (higher score = higher death priority)
        score = age_factor + energy_factor + capability_factor
        scores.append((ag, score))

    # Sort agents by their scores (descending: higher score = higher death priority)
    sorted_agents = sorted(scores, key=lambda score_entry: score_entry[1], reverse=True)

    # Randomly select 1-2 agents to kill, based on highest scores
    num_to_kill = random.randint(2, 3)
    agents_to_kill = [agent_score[0] for agent_score in sorted_agents[:num_to_kill]]

    # Mark selected agents as dead
    for ag in agents_to_kill:
        ag.alive = False
        ag.state = AgentState.DEAD
        print(f"[Death] Agent {ag.id}: Age={ag.age}, Energy={ag.energy}, "
              f"Capability={ag.capability}, Death Score={dict(scores)[ag]:.2f}")


class Food:
    id_counter = 0

    def __init__(self, food_position_x, food_position_y, food_type):
        self.x = food_position_x
        self.y = food_position_y
        self.type = food_type
        self.id = Food.id_counter  # Assign unique ID
        Food.id_counter += 1

        if self.type == "unlocked":
            self.color = (255, 180, 180)
            self.radius = 7
            self.energy = 1
        elif self.type == "locked":
            self.color = (255, 100, 100)
            self.radius = 10
            self.energy = 5
            self.is_locked = False
            self.lock_time = None
            self.locked_counter = 0

    def draw(self, food_canvas):
        pygame.draw.circle(food_canvas, self.color, (self.x, self.y), self.radius)

    def lock_food(self):
        """Lock food"""
        if self.type == "locked":
            self.is_locked = True
            self.lock_time = game_time  # Record lock time

    def unlock_food(self):
        """Unlock Food"""
        if self.type == "locked":
            self.is_locked = False
            self.lock_time = None

    @staticmethod
    def update_total_energy():
        """Recalculate total energy"""
        global total_energy
        total_energy = sum(item.energy for item in locked_foods)


# Def agent state
class AgentState:

    DEAD = "dead"
    MOVING_TO_VILLAGE = "moving_to_village"
    REPRODUCING = "reproducing"
    IDLE = "idle"
    INITIATING_COOPERATION = "initiating_cooperation"
    MOVE_TO_COOPERATION = "move_to_cooperation"
    COOPERATION = "cooperation"
    PAUSE = "pause"


class Agent:
    all_agents = []
    csv_file_path = "agent_matrix.csv"

    def __init__(self, agent_position_x, agent_position_y, agent_id, energy, agent_gender,
                 state=AgentState.IDLE, generation_count=1,  parents_id=None):
        #  Agent.all_agents.append(self)
        #  Agent.all_agents.append(self)
        self.x = agent_position_x
        self.y = agent_position_y
        self.id = agent_id
        self.gender = agent_gender
        self.radius = 10
        self.energy = energy
        self.state = state
        self.color = state_color[self.state]
        self.parameter_c = 0.01
        self.parameter_u = 1
        self.acquired_skills = 0
        self.experience = 0
        self.capability = np.random.normal(100, self.parameter_c)
        self.wC = 1
        self.wE = 0

        # capability + estimated by alpha_score
        self.alpha_score = self.capability * self.wC + self.experience * self.wE
        # Assume that the stamina value is between 1 and 10
        self.intelligence = 0
        # Define the boundaries of the speed range
        self.min_speed = -10
        self.max_speed = 10
        self.parents_id = parents_id
        # Set the uniform speed for all agents
        uniform_speed_x = random.uniform(self.min_speed, self.max_speed)
        uniform_speed_y = random.uniform(self.min_speed, self.max_speed)
        self.speed_x = uniform_speed_x
        self.speed_y = uniform_speed_y
        self.acceleration_x = random.choice([-1, 1])
        self.acceleration_y = random.choice([-1, 1])
        self.age = 0  # Add age attribute to Agent
        self.alive = True
        self.target_locked_food = None
        self.target_village = None  # List to track who requested cooperation from this all_agent
        self.team_members = []
        self.d = 4
        self.nearby_locked_food = []
        self.nearby_idle_agents = []
        self.speaker = []
        self.listeners = []
        self.allocation_ratios = []
        self.time_speaker = 0
        self.time_listener = 0
        self.pause_start_time = None
        self.generation_count = generation_count

        # Add inherited_resources, the initial value is 0
        self.inherited_resources = 0

    def update_experience_from_dataframe(self, df):
        """
        Elite mechanism: Experience is increased
        only for active agents with a significant proportion of speakers
        """
        try:
            # Step 1: Verify DataFrame type
            if not isinstance(df, pd.DataFrame):
                raise TypeError(f"df should be a pandas DataFrame, but got {type(df)}")

            # Step 2: Make sure you include the ID column
            if 'id' not in df.columns:
                raise ValueError("DataFrame does not contain 'id' column!")

            # Step 3: Match the record of the current agent (convert ID to string)
            df['id'] = df['id'].astype(str)
            agent_data = df[df['id'] == str(self.id)]

            if agent_data.empty:
                print(f"Warning: Agent ID {self.id} not found in DataFrame!")
                return

            # Step 4: Get interaction data
            self.time_speaker = int(agent_data.iloc[0]['time_speaker'])
            self.time_listener = int(agent_data.iloc[0]['time_listener'])

            # Step 5: Check if the minimum interaction requirement is met
            total_interactions = self.time_speaker + self.time_listener
            if total_interactions < 150:
                return  

            # Step 6: Calculate the speaker ratio
            ratio_speaker = self.time_speaker / total_interactions

            # Step 7: Elite mechanism experience calculation logic
            upper_threshold = 0.7  # Static threshold, which can be adjusted dynamically later
            base_reward = 0.002  # Experience reward base
            experience_gain = 0

            if ratio_speaker > upper_threshold:
                # Only agents with a high speaker ratio can gain experience
                experience_gain = base_reward * (ratio_speaker - upper_threshold)
                self.experience += experience_gain

            # Step 8: Limit the maximum experience value to 10% of ability
            max_experience = float(self.capability) * 0.1
            self.experience = min(self.experience, max_experience)

            # Step 9: Update alpha_score (ability + experience)
            self.alpha_score = self.capability * self.wC + self.experience * self.wE

        except Exception as exception_error:
            print(f"Error updating experience from DataFrame: {exception_error}")

    def draw(self, agent_canvas):
        """
        Draw a small proxy circle and display the real-time energy value at the center of the circle.
        """
        # Draw a small circle using integer center coordinates
        pygame.draw.circle(agent_canvas, self.color, (int(self.x), int(self.y)), self.radius)

        # Displays real-time energy value in the center of the circle
        # Modify the font and size (change the font type to Arial and size to 16)
        custom_font = pygame.font.SysFont('Arial', 12, bold=True)
        energy_text = custom_font.render(f"{int(self.energy)}",
                                         True, (255, 255, 255))
        text_rect = energy_text.get_rect(center=(int(self.x), int(self.y)))  # Center the text
        agent_canvas.blit(energy_text, text_rect)  # Draw text onto agent_canvas

    def update_energy_and_age(self):
        # Energy decreases by 0.1, age increases by 0.2 per tick
        self.energy -= 0.035
        self.age += 0.001
        if self.energy <= 0:
            print(f"{self.id}Starving")
            if self.alive:  # Check if it has been marked as dead
                self.state = AgentState.DEAD

    def die(self):
        self.alive = False
        print(f"Agent {self.id} has died (age: {self.age}, energy: {self.energy}).Starvation and other")
        return
        # write_death_to_csv(self.id) and record dead Agents to a CSV file

    def get_nearby_agents(self):
        nearby_free_agents = []
        for nearby_free_agent in Agent.all_agents:
            # Avoid adding the same Agent repeatedly, and do not include the current object itself
            if (nearby_free_agent != self
                    and nearby_free_agent.id != self.id
                    and nearby_free_agent.state == AgentState.IDLE
                    and self.distance_to((nearby_free_agent.x, nearby_free_agent.y)) <= 100
                    and nearby_free_agent not in nearby_free_agents):  # Check if it is already in the list
                nearby_free_agents.append(nearby_free_agent)
        return nearby_free_agents

    def get_nearby_locked_food(self):
        return [locked_food_item for locked_food_item in locked_foods
                if locked_food_item.type == "locked"
                and self.distance_to((locked_food_item.x, locked_food_item.y)) <= 70
                and not locked_food_item.is_locked
                and locked_food_item is not None]

    def update_nearby_info(self):
        self.nearby_locked_food = self.get_nearby_locked_food()
        self.nearby_idle_agents = self.get_nearby_agents()

    def check_state(self):
        # check and update
        self.update_nearby_info()
        # Default to IDLE state only if no other conditions match
        # check if alive state = AgentState.DEAD
        if self.energy <= 0 or not self.alive:
            self.state = AgentState.DEAD
            self.color = state_color[self.state]
            return

        if (self.state == AgentState.MOVE_TO_COOPERATION
                or self.state == AgentState.COOPERATION
                or self.state == AgentState.PAUSE):
            pass

        # Check if energy is more than 10 state = Reproduction or Move to village
        elif self.energy > 10:
            closest_village, closest_distance = min(
                ((current_village, self.distance_to((current_village[0], current_village[1]))) for current_village in
                 villages),
                key=lambda distance_pair: distance_pair[1]
            )
            # Check if distance to village more than village radius state = Move to village
            if closest_distance > closest_village[2] - 20:  # Out of village radius
                self.state = AgentState.MOVING_TO_VILLAGE
                self.color = state_color[self.state]
                self.target_village = (closest_village[0], closest_village[1], closest_village[2])
                return
            # Check if distance to village less than village radius state =Reproduction
            elif closest_distance <= closest_village[2] - 20:  # within the village
                self.state = AgentState.REPRODUCING
                self.color = state_color[self.state]
                # A check here to make sure target_village is not None

        elif self.energy < 10:

            # check if self.state = AgentState.INITIATING_COOPERATION
            if self.nearby_locked_food:
                if len(self.nearby_locked_food) == 1:
                    self.target_locked_food = self.nearby_locked_food[0]  # Return directly if there is only one food
                elif len(self.nearby_locked_food) > 1:
                    # Use the min function to select the food closest to you
                    self.target_locked_food = (
                        min(self.nearby_locked_food, key=lambda ideal_locked:
                            self.distance_to((ideal_locked.x, ideal_locked.y))))

                # Set the state to INITIATING_COOPERATION and MOVE_TO_COOPERATION
                if len(self.nearby_idle_agents) >= 2:
                    self.target_locked_food = self.nearby_locked_food[0]
                    self.state = AgentState.INITIATING_COOPERATION
                    return
                elif len(self.nearby_idle_agents) < 2:
                    self.state = AgentState.IDLE
                    return

            else:
                self.state = AgentState.IDLE

    def move(self):
        # check
        if self.state == AgentState.IDLE:
            self.idle_movement()

        if self.state == AgentState.MOVING_TO_VILLAGE:
            self.move_to_village()

        if self.state == AgentState.REPRODUCING:
            self.reproduce(village_agents)

        if self.state == AgentState.INITIATING_COOPERATION:
            self.initiate_cooperation()

        if self.state == AgentState.MOVE_TO_COOPERATION:
            self.move_to_locked_food()

        if self.state == AgentState.PAUSE:
            self.waiting_cooperation()

        # If all_agent is already cooperating, move toward the target locked final_
        if self.state == AgentState.COOPERATION:
            self.selected_speaker_and_listeners(agent_manager)

        if self.state == AgentState.DEAD:
            self.die()

    def initiate_cooperation(self):
        """
        Initialize cooperation by selecting team members and assigning them to the same task.
        """
        # Calculate the total alpha_score of all nearby idle agents
        # Check if there are no nearby idle agents
        if not self.nearby_idle_agents:
            print(f"[Error] Agent {self.id} has no nearby idle agents for cooperation.")
            self.target_locked_food.unlock_food()
            self.target_locked_food = None
            self.check_state()
            return

        # Check if there are fewer than 2 nearby idle agents
        if len(self.nearby_idle_agents) < 2:
            self.target_locked_food.unlock_food()
            self.target_locked_food = None
            self.check_state()
            return

        # Randomly select two different agents from nearby_idle_agents
        while True:
            selected_agents = random.sample(self.nearby_idle_agents, k=2)  # Randomly select two different agents
            if selected_agents[0].id != selected_agents[1].id:
                break  # Ensure selected agents have different IDs

        # Add self to team members
        self.team_members = selected_agents + [self]

        # Assign target and state to selected team members
        for team_member in self.team_members:
            team_member.target_locked_food = self.target_locked_food  # Assign the same target food to all members
            team_member.state = AgentState.MOVE_TO_COOPERATION
            team_member.team_members = self.team_members

        # Process unselected agents
        unselected_agents = [unselected_agent for unselected_agent in self.nearby_idle_agents if
                             unselected_agent not in self.team_members]
        for unselected_agent in unselected_agents:
            unselected_agent.check_state()  # Set unselected agents to IDLE
            unselected_agent.target_locked_food = None  # Clear target food

    def move_to_locked_food(self):
        """
        Logic for moving towards the target_locked_food, inheriting it from team members if needed.
        """
        # Check if there is target_locked_food
        self.target_locked_food.lock_food()
        if not self.target_locked_food:
            # No target_locked_food, check team members
            print("Can't find anything to eat")
            if not self.team_members or len(self.team_members) == 0:
                # If there is no team member, report an error and call check_state
                print(f"[Error] Agent {self.name} has no team members and no target_locked_food.")
                self.check_state()
                return

            # Check if target_locked_food is consistent among team members
            team_target_foods = {
                member.target_locked_food for member in self.team_members if member != self
            }
            team_target_foods.discard(None)  # Remove invalid targets

            if len(team_target_foods) == 1:
                # Team members have the same goals and inherit the goals
                self.target_locked_food = team_target_foods.pop()
                print(f"Agent {self.name} inherits target_locked_food from team members.")
            else:
                # Team member goals are inconsistent or invalid, report an error and call check_state
                print(f"[Error] Agent {self.name}: Inconsistent or missing target_locked_food among team members.")
                self.check_state()
                return
        # If there is a valid target_locked_food, execute the move logic
        else:
            for team_member in self.team_members:
                self.target_locked_food = team_member.target_locked_food

            if (self.distance_to((self.target_locked_food.x, self.target_locked_food.y))
                    <= self.target_locked_food.radius + self.radius + epsilon):

                # If the target food is reached, set the state to cooperation
                self.state = AgentState.PAUSE
                self.pause_start_time = game_time

            else:
                # Move to the target location
                self.move_toward(self.target_locked_food.x, self.target_locked_food.y)
                self.state = AgentState.MOVE_TO_COOPERATION

    def waiting_cooperation(self):
        # Confirm whether all team members have reached the target
        all_paused = all(member.state == AgentState.PAUSE for member in self.team_members)
        # Checks if any member's state is neither PAUSE nor MOVE_TO_COOPERATION
        member_disappear = any(
            member.state not in {AgentState.PAUSE, AgentState.MOVE_TO_COOPERATION}
            for member in self.team_members
        )
        if all_paused:
            for member in self.team_members:
                member.state = AgentState.COOPERATION
        if member_disappear:
            for rel_member in self.team_members:
                print(f"rel_member {rel_member.id}, state{rel_member.state} ")
                rel_member.reset_cooperation()
        else:
            self.state = AgentState.PAUSE

    def cooperate(self, local_agent_manager):
        print(f"Print food before cooperation {self.target_locked_food}")
        """Execute cooperation logic"""
        if self.all_team_members_cooperating():
            if not self.target_locked_food:
                print(f"case 1")
                self.check_state()
                return

            if not self.get_team_members_alive():
                print(f"case 2")
                # If a member dies, stop cooperating
                self.state = AgentState.IDLE
                return

            # All members are alive and have arrived, execute cooperation logic
            self.selected_speaker_and_listeners(local_agent_manager)
        else:
            print(f"Not yet")

    def get_team_members_alive(self):
        """Check if all team_members are alive"""
        return all(team_member.alive for team_member in self.team_members)

    def all_team_members_cooperating(self):
        """Check if all team_members are in cooperation state"""
        return all(team_member.state == AgentState.COOPERATION for team_member in self.team_members)

    def selected_speaker_and_listeners(self, local_agent_manager):
        """
        Select a speaker and negotiate with the listeners, then allocate energy.
        """

        if not self.team_members:

            print(f"Came here")
            self.check_state()
            return  # If there are no team members, exit the function

        # Calculate speaker probability
        self.calculate_speaker_and_listeners()

        # Calculate d
        self.calculate_d_values()

        # Calculate the allocation ratio
        self.calculate_allocation_ratios()

        # Notify all team members and execute tasks
        self.assign_roles_and_execute_tasks(local_agent_manager)

    def calculate_speaker_and_listeners(self, beta=5):
        """
        Reselect speakers and listeners using a Softmax distribution.
        :param beta: Softmax-temperature's parameter.
        """
        total_alpha_score = sum(team_member.alpha_score for team_member in self.team_members)
        if total_alpha_score == 0:
            raise ValueError("Total alpha_score is zero. Cannot calculate speaker probabilities.")

        # Extract the alpha_score of all members
        alpha_scores = [team_member.alpha_score for team_member in self.team_members]

        # Use Softmax to calculate the probability of being a speaker
        speaker_probabilities = self.softmax(alpha_scores, beta)

        # Select speaker
        self.speaker = random.choices(self.team_members, weights=speaker_probabilities, k=1)[0]
        self.speaker.time_speaker += 1

        # Select listeners
        self.listeners = [team_member for team_member in self.team_members if team_member != self.speaker]
        for listener in self.listeners:
            listener.time_listener += 1

    def softmax(self, values, beta=3):
        """
        Computes a Softmax probability distribution, avoiding OverflowError.
        :param values: List of input values (e.g. alpha_score).
        :param beta: Temperature parameter to control the effect of variance.
        :return: List of Softmax probability distributions.
        """
        # Prevent overflow: find the maximum value in values and shift it
        max_value = max(beta * v for v in values)
        exp_values = [math.exp(beta * v - max_value) for v in values]  # Subtract max_value pan
        total = sum(exp_values)  # Normalization
        return [v / total for v in exp_values]

    def calculate_d_values(self):
        """
        Calculate the d value based on alpha_score.
        """
        sorted_team_members = sorted(self.team_members, key=lambda d_x: d_x.alpha_score, reverse=True)

        speaker_rank_percentile = (sorted_team_members.index(self.speaker) + 1) / len(sorted_team_members)
        self.speaker.d = 0.5 + 0.5 * speaker_rank_percentile

        for listener in self.listeners:
            listener_rank_percentile = (sorted_team_members.index(listener) + 1) / len(sorted_team_members)
            listener.d = 0.5 * listener_rank_percentile

    def calculate_allocation_ratios(self):
        """
        Calculate the allocation ratio for each member.
        """
        d_0 = 1
        d_final = d_0 + sum(
            (self.speaker.alpha_score - listener.alpha_score) * (self.speaker.d - listener.d)
            for listener in self.listeners
        ) / len(self.listeners)

        total_d = sum(1 + d_final * team_member.alpha_score for team_member in self.team_members)
        self.allocation_ratios = [
            (1 + d_final * team_member.alpha_score) / total_d for team_member in self.team_members
        ]

    def assign_roles_and_execute_tasks(self, local_agent_manager):
        """
        Assign speakers and listeners to team members and execute tasks.
        """
        for team_member in self.team_members:
            team_member.speaker = self.speaker
            team_member.listeners = self.listeners
            team_member.perform_group_task(local_agent_manager)

    def perform_group_task(self, local_agent_manager):
        """Perform team tasks, including energy allocation, weight update, and state reset."""
        global total_energy

        if not self.target_locked_food:
            return  # Return directly to avoid subsequent operation errors
        # Make sure target_locked_food is a single object and not a list
        if isinstance(self.target_locked_food, list) and len(self.target_locked_food) > 0:
            self.target_locked_food = self.target_locked_food[0]

        # 1. Energy partitioning and removal of energy-depleting foods
        target_total_energy = 5  # Total energy of current target food
        for team_member, ratio in zip(self.team_members, self.allocation_ratios):
            gained_energy = target_total_energy * ratio  # The energy obtained by each member
            team_member.energy += gained_energy  # Increase the energy of members

        # Ensure target_locked_food energy attribute exists
        if hasattr(self.target_locked_food, 'energy'):
            self.target_locked_food.energy = 0

        # 2. Weight update mechanism
        # Define weight decay coefficient
        # Assume that the current agent_manager is an instance of AgentManager

        local_agent_manager.update_matrix_weight(self)

        # Check if the food exists in the locked_foods list before trying to remove it
        if self.target_locked_food in locked_foods:
            locked_foods.remove(self.target_locked_food)

            total_energy -= 5
            self.check_state()
        else:
            self.check_state()

        # 3. Reset team_members' cooperation status
        for team_member in self.team_members:

            team_member.reset_cooperation()
            # Assume that each member has a method to reset the cooperation-related state

    def reset_cooperation(self):

        """Reset the cooperation state for all agents involved in the task."""
        for team_member in self.team_members:
            team_member.target_locked_food.unlock_food()
            team_member.target_locked_food = None
            team_member.team_members = []
            team_member.speaker = []
            team_member.listeners = []
            team_member.state = AgentState.IDLE
            # Reset the current all_agent (self)

    def move_to_village(self):
        # Define how the all_agent decides which village to go to
        self.color = state_color[self.state]
        if self.target_village:
            self.move_toward(self.target_village[0], self.target_village[1])
            if self.distance_to(self.target_village) < self.target_village[2]:
                self.state = AgentState.REPRODUCING
        else:
            self.target_village = villages[random.randint(0, len(villages) - 1)]  # Randomly choose a village
            self.move_toward(self.target_village[0], self.target_village[1])

        self.check_state()

    def distance_to(self, position):
        return ((self.x - position[0]) ** 2 + (self.y - position[1]) ** 2) ** 0.5

    def move_toward(self, target_x, target_y):
        # check
        # print(f"Agent {self.id} moving toward ({target_x}, {target_y})")
        move_speed = 15  # Adjust this value to change the speed
        direction_x = target_x - self.x
        direction_y = target_y - self.y
        distance = (direction_x ** 2 + direction_y ** 2) ** 0.5
        if distance <= 0:
            self.x = target_x
            self.y = target_y
        else:
            self.x += (direction_x / distance) * move_speed
            self.y += (direction_y / distance) * move_speed

    def idle_movement(self):
        # Update Location
        self.color = state_color[self.state]
        self.x += self.speed_x
        self.y += self.speed_y

        # Using the global variables screen_width and screen_height
        if self.x <= 0 or self.x >= screen_width:
            self.speed_x = -self.speed_x
            self.acceleration_x = -self.acceleration_x
        if self.y <= 0 or self.y >= screen_height:
            self.speed_y = -self.speed_y
            self.acceleration_y = -self.acceleration_y

        # Update the speed based on the current acceleration,
        # ensuring that the speed is within the min_speed and max_speed range of the instance
        self.speed_x = max(self.min_speed, min(self.max_speed, self.speed_x + self.acceleration_x))
        self.speed_y = max(self.min_speed, min(self.max_speed, self.speed_y + self.acceleration_y))

        # Regular check status call
        self.check_state()

    def reproduce(self, local_village_agents):
        """
        Handles agent spawning logic.
        :param local_village_agents: List of agents in the current village.
        """
        # Reduce your own energy
        self.energy -= 0.05

        # Check if the status is breeding
        if self.state == AgentState.REPRODUCING:
            # Make sure the current agent is added to the village agent list
            if self not in local_village_agents:
                local_village_agents.append(self)

            # Identifying potential breeding partners
            candidate_breed_partners = [
                potential_partner for potential_partner in local_village_agents
                if potential_partner.state == AgentState.REPRODUCING
                and potential_partner.gender != self.gender
                and potential_partner.target_village == self.target_village
            ]

            if candidate_breed_partners:
                # Randomly select a candidate breeding partner
                couple_partner = random.choice(candidate_breed_partners)

                # Get the alpha_score ranking of all alive agents (alive == True)
                alive_agents = [ag for ag in Agent.all_agents if ag.alive]
                sorted_agents = sorted(alive_agents, key=lambda ag: ag.alpha_score)
                median_rank = len(sorted_agents) // 2
                self_rank = sorted_agents.index(self)
                partner_rank = sorted_agents.index(couple_partner)

                # Determine the number of births: Dynamically adjust according to alpha_score ranking
                if self_rank >= median_rank or partner_rank >= median_rank:
                    base_children = 2  # Below the median, more children
                else:
                    base_children = 1  # Above the median, fewer children

                # Update lambda_value and calculate the probability of fertility
                update_lambda_value()
                birth_probability = lambda_value * 1
                num_children = min(base_children, max(0, int(random.gauss(2.2, 1) * birth_probability)))

                # Deduct the energy of parents
                self.energy -= 2 * num_children

                couple_partner.energy -= 2 * num_children

                # Reproduction logic: spawning new agents
                for _ in range(num_children):
                    self.breed_agent(self.target_village, couple_partner)

                # Set parent speed and random direction to exit the village
                self.speed_x = random.uniform(self.min_speed, self.max_speed)
                self.speed_y = random.uniform(self.min_speed, self.max_speed)
                couple_partner.speed_x = random.uniform(self.min_speed, self.max_speed)
                couple_partner.speed_y = random.uniform(self.min_speed, self.max_speed)

                # Update the parent's status to idle
                self.check_state()
                couple_partner.check_state()

            else:
                # If there are no candidate breeding objects, the energy is insufficient and the village is withdrawn.
                if self.energy < 10:
                    # Set the state to idle
                    self.state = AgentState.IDLE

                    # Randomly set the speed to simulate leaving the village
                    self.speed_x = random.uniform(self.min_speed, self.max_speed)
                    self.speed_y = random.uniform(self.min_speed, self.max_speed)

                    # Exit village logic, can be removed from local_village_agents
                    if self in local_village_agents:
                        local_village_agents.remove(self)

                    # Update status check to complete logic
                    self.check_state()

    @staticmethod
    def calculate_acquired_skills(parents_id, file_path='agent_data.csv'):
        """
        Calculates acquired_skills based on the parent's time_speaker times.
        Loads agent_data from the specified file.
        """
        # Loading data from a CSV file
        agent_data = pd.read_csv(file_path)

        if parents_id is None:  # The first generation Agent has no parents, so it returns 0 directly.
            return 0

        parent_ids = parents_id.split("_")  # Separate Parent ID
        total_speaker_time = 0  # The total number of times the parents became speakers

        for parent_id in parent_ids:
            parent_data = agent_data[agent_data['id'] == parent_id]
            if parent_data.empty:
                print(f"Warning: Parent ID {parent_id} not found in {file_path}. Defaulting to 0 speaker time.")
                continue  # If the parent ID does not exist, skip it and default its speaker time to 0

            # Get the parent's time_speaker
            time_speaker = parent_data['time_speaker'].values[0]
            total_speaker_time += time_speaker

        # Calculate acquired_skills based on total speaker times
        acquired_skills = total_speaker_time * 0.5  # Assume that each speaker contributes 0.5 skill value

        return acquired_skills

    def breed_agent(self, born_village_location, partner):
        if born_village_location is None:
            return  # Exit the method if no village is set

        child_x = born_village_location[0]
        child_y = born_village_location[1]
        child_gender = random.choice(['male', 'female'])

        # Parent generation determination
        parent1_generation = self.generation_count
        parent2_generation = partner.generation_count
        child_generation = max(parent1_generation, parent2_generation) + 1

        # Heritability parameters
        heritability_factor = 0.9
        parent_capabilities = [self.capability, partner.capability]
        max_parent_capability = max(parent_capabilities)
        avg_parent_capability = sum(parent_capabilities) / len(parent_capabilities)

        # MODIFIED: Remove random_perturbation and only keep the main genetic items
        child_capability = (
                heritability_factor * max_parent_capability +
                (1 - heritability_factor) * avg_parent_capability
        )

        # Simplified mutation logic (keep mutation controlled by parameter_u)
        mutation_probability = 0.2
        if random.random() < mutation_probability:
            mutation = np.random.normal(loc=0, scale=self.parameter_u)
            child_capability += mutation

        # Lower limit protection
        child_capability = max(child_capability, 1)

        # Create a newborn agent
        child_id = f"{self.id}-{len(Agent.all_agents)}"
        new_agent = Agent(
            child_x, child_y, child_id,
            random.uniform(6, 7),
            agent_gender=child_gender,
            state=AgentState.IDLE,
            generation_count=child_generation
        )
        new_agent.capability = child_capability
        child_experience = 0
        new_agent.alpha_score = child_capability * self.wC + child_experience * self.wE

        # Ensure ID uniqueness
        if any(new_ag.id == child_id for new_ag in Agent.all_agents):
            raise ValueError(f"Duplicate ID detected: {child_id}")

        Agent.all_agents.append(new_agent)
        agent_manager.register_new_agent(new_agent)

    def common_update_tasks(self):
        self.update_energy_and_age()
        self.update_nearby_info()
        self.check_state()
        self.color = state_color[self.state]

    def update(self):
        # Call the refactored common tasks
        self.common_update_tasks()
        self.move()


class AgentManager:
    def __init__(self, agents, csv_file_path="agent_matrix.csv"):
        """
        Initialize the Agent management class.
        :param agents: List of all current Agent instances.
        :param csv_file_path: CSV file path where the matrix is stored.
        """
        self.agents = agents
        self.csv_file_path = csv_file_path

    def initialize_matrix_csv(self):
        """
        Initialize an N*N CSV table, with the horizontal
        and vertical axes representing the Agent IDs, and all values initialized to 0.
        """
        # Dynamically generate agent_ids
        agent_ids = [str(init_ag.id) for init_ag in Agent.all_agents]

        # Create a CSV file and write initial data
        with open(self.csv_file_path, mode="w", newline="") as file:
            writer = csv.writer(file)

            # Write header (horizontal axis)
            writer.writerow([""] + agent_ids)

            # Write each row of data (vertical axis)
            for agent_id in agent_ids:
                writer.writerow([agent_id] + [0] * len(agent_ids))

    def save_agents_to_csv(self, file_path=None):
        """
        Write all Agent data to a CSV file, including id, alive, time_speaker, time_listener, capability,
        acquired_skills, alpha_score and age.
        :param file_path: Specifies the path of the CSV file, saved to 'agent_data.csv' by default.
        """
        # If no path is provided, it will be saved to 'agent_data.csv' by default
        if file_path is None:
            file_path = 'agent_data.csv'

        # Update the table header and add age
        headers = ['id', 'alive', 'time_speaker', 'time_listener', 'capability', 'experience', 'alpha_score',
                   'acquired_skills',
                   'age']

        # Prepare data for CSV file
        csv_data = []
        for current_agent in self.agents:
            # Collect attribute data for each Agent
            agent_data = [
                current_agent.id,  # Agent ID
                current_agent.alive,  # Survival
                current_agent.time_speaker,  # times of become a speaker
                current_agent.time_listener,  # times of become a listener
                f"{current_agent.capability:.2f}",  # Capability to retain two decimal places
                f"{current_agent.experience:.2f}",
                f"{current_agent.alpha_score:.2f}",  # alpha_score with two decimal places
                f"{current_agent.acquired_skills:.2f}",  # acquired_skills to two decimal places

                current_agent.age,  # Agent Age
            ]
            csv_data.append(agent_data)

        # Writing data to a CSV file
        with open(file_path, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            # Write header
            writer.writerow(headers)
            # Write a row of data for each Agent
            writer.writerows(csv_data)

    def add_agent_to_matrix(self, new_agent_id):
        """
        Add the ID of the new Agent to the horizontal and vertical headers of the matrix CSV.
        """
        if not os.path.exists(self.csv_file_path):
            # If the file does not exist, initialize the matrix
            self.initialize_matrix_csv()

        # Reading an existing CSV file
        with open(self.csv_file_path, mode="r", newline="") as file:
            reader = list(csv.reader(file))
            header = reader[0] if reader else [""]
            rows = reader[1:] if len(reader) > 1 else []  # Data section

        # Check if the new ID already exists
        if str(new_agent_id) in header[1:]:
            return  # If the ID already exists, no need to add it

        # Add New ID
        header.append(str(new_agent_id))  # Make sure ID is a string.
        for row in rows:
            row.append("0")  # Add the string "0" to each line
        rows.append([str(new_agent_id)] + ["0"] * (len(header) - 1))  # add new line

        # Write back the updated matrix
        with open(self.csv_file_path, mode="w", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(header)
            writer.writerows(rows)

    def register_new_agent(self, new_agent):
        """
        Add the new Agent to the global list and register it to the matrix.
        """
        self.add_agent_to_matrix(new_agent.id)

    def update_matrix_weight(self, ag):
        # decay = 0.85

        # Check if speaker is set
        if ag.speaker is None:
            print(f"Error: Agent {ag.id} has no speaker assigned.")
            return

        # Check if listeners are set
        if not ag.listeners:
            print(f"Error: Agent {ag.id} has no listeners assigned.")
            return

        agent_ids = [str(init_ag.id) for init_ag in Agent.all_agents]
        weight_matrix = {}

        # heck if the CSV file exists
        if os.path.exists(self.csv_file_path):
            with open(self.csv_file_path, mode="r", newline="", encoding="utf-8") as file:
                reader = csv.reader(file)
                rows = list(reader)
                headers = rows[0][1:]  # Extract the headers (listener and speaker IDs)
                for row in rows[1:]:
                    listener_id = row[0]
                    weight_matrix[listener_id] = {headers[i]: float(row[i + 1]) for i in range(len(headers))}

                    """
                                # Decrease all weights
            for listener_id in weight_matrix:
                for speaker_id in weight_matrix[listener_id]:
                    weight_matrix[listener_id][speaker_id] *= decay
                    """
        else:
            # If the file does not exist, initialize the matrix
            self.initialize_matrix_csv()
            weight_matrix = {listener_id: {speaker_id: 0.0 for speaker_id in agent_ids}
                             for listener_id in agent_ids}

        # Update the weight matrix
        speaker_id = str(agent.speaker.id)
        for listener in agent.listeners:
            listener_id = str(listener.id)

            old_weight = weight_matrix[listener_id][speaker_id]
            new_weight = 1
            weight_matrix[listener_id][speaker_id] = old_weight + new_weight

        # Writing back to a CSV file
        with open(self.csv_file_path, mode="w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([""] + agent_ids)
            for listener_id in weight_matrix:
                row = [listener_id] + [f"{weight_matrix[listener_id].get(speaker_id, 0.0):.2f}" for speaker_id in
                                       agent_ids]
                writer.writerow(row)

        """
            old_weight = weight_matrix[listener_id][speaker_id] * decay
            new_weight = 1 * (1 - decay)
            weight_matrix[listener_id][speaker_id] = old_weight + new_weight
        """

    def initialize_filtered_matrix_csv(self, filtered_matrix_path):
        """
        Initialize the filtered_agent_matrix.csv file, the structure is empty.
        :param filtered_matrix_path: The output filtered_agent_matrix.csv file path.
        """
        agent_ids = [str(ag.id) for ag in self.agents]  # Get a list of all agent IDs

        # Create an empty DataFrame
        empty_matrix = pd.DataFrame(0, index=agent_ids, columns=agent_ids)

        # Save to the specified path
        empty_matrix.to_csv(filtered_matrix_path)

    def update_filtered_agent_matrix(self, agent_data_path, filtered_matrix_path):
        """
        Update filtered_agent_matrix.csv to keep only live agents.
        :param agent_data_path: CSV file path for agent data.
        :param filtered_matrix_path: Output filtered_agent_matrix.csv file path.
        """
        try:
            # Read agent_data and matrix data
            agent_data = pd.read_csv(agent_data_path)
            agent_matrix = pd.read_csv(self.csv_file_path, index_col=0)

            # Unify the index type as string
            alive_agents = agent_data[agent_data['alive']]['id'].astype(str).tolist()
            agent_matrix.index = agent_matrix.index.astype(str)
            agent_matrix.columns = agent_matrix.columns.astype(str)

            # Filter IDs that exist in the matrix index
            valid_alive_agents = [ag for ag in alive_agents if ag in agent_matrix.index]

            if not valid_alive_agents:
                print("Warning: No valid alive agents found in the matrix.")
                return

            # Filter the matrix based on valid_alive_agents
            filtered_matrix = agent_matrix.loc[valid_alive_agents, valid_alive_agents]

            # 保存到 filtered_agent_matrix.csv
            filtered_matrix.to_csv(filtered_matrix_path)

        except Exception as exception_error:
            print(f"Error updating filtered agent matrix: {exception_error}")


class TrophicIncoherenceAnalyzer:
    def __init__(
            self,
            filtered_file_path="filtered_agent_matrix.csv",
            unfiltered_file_path="agent_matrix.csv",
            filtered_results_file="filtered_trophic_incoherence_results.csv",
            unfiltered_results_file="unfiltered_trophic_incoherence_results.csv"
    ):
        """
        Initialize the analyzer to compute Trophic Incoherence for both filtered and unfiltered matrix files.

        :param filtered_file_path: Path to the filtered matrix file (default: filtered_agent_matrix.csv).
        :param unfiltered_file_path: Path to the unfiltered matrix file (default: agent_matrix.csv).
        :param filtered_results_file: Path to save the results calculated from the filtered matrix
        (default: filtered_trophic_incoherence_results.csv).
        :param unfiltered_results_file: Path to save the results calculated from the unfiltered matrix
        (default: unfiltered_trophic_incoherence_results.csv).
        """
        self.filtered_file_path = filtered_file_path
        self.unfiltered_file_path = unfiltered_file_path
        self.filtered_results_file = filtered_results_file
        self.unfiltered_results_file = unfiltered_results_file

    def compute_trophic_incoherence(self, file_path):
        """
        Compute the Trophic Incoherence F(h) from the specified file.
        """
        agent_weights = pd.read_csv(file_path)

        # # Extract weight matrix
        weight_matrix = agent_weights.iloc[:, 1:]
        node_indices = list(weight_matrix.columns)

        # Constructing edge weight data
        edges = [
            (node_indices[i], node_indices[j], round(weight_matrix.iloc[i, j], 2))
            for i in range(len(node_indices))
            for j in range(len(node_indices))
            if weight_matrix.iloc[i, j] > 0
        ]
        edges_df = pd.DataFrame(edges, columns=["source", "target", "weight"])

        # Calculate in and out weights
        in_weights = edges_df.groupby('target')['weight'].sum().round(2)
        out_weights = edges_df.groupby('source')['weight'].sum().round(2)

        # All nodes and their weights
        nodes = list(set(edges_df['source']).union(set(edges_df['target'])))
        u_weights = {node: round(in_weights.get(node, 0) + out_weights.get(node, 0), 2) for node in nodes}
        v_weights = {node: round(in_weights.get(node, 0) - out_weights.get(node, 0), 2) for node in nodes}

        # Constructing the Laplacian Matrix
        n = len(nodes)
        node_index = {node: i for i, node in enumerate(nodes)}

        weight_matrix_np = np.zeros((n, n))
        for _, row in edges_df.iterrows():
            source = row['source']
            target = row['target']
            if source in node_index and target in node_index:
                weight_matrix_np[node_index[source], node_index[target]] = row['weight']

        u_diag = np.diag([u_weights[node] for node in nodes])
        lambda_matrix = u_diag - weight_matrix_np - weight_matrix_np.T

        # Solve the equation to calculate h
        v_vector = np.array([v_weights[node] for node in nodes])
        trophic_levels = np.linalg.pinv(lambda_matrix).dot(v_vector)

        # calculate F(h)
        trophic_incoherence = sum(
            weight_matrix_np[i, j] * (trophic_levels[j] - trophic_levels[i] - 1) ** 2
            for i in range(n)
            for j in range(n)
            if weight_matrix_np[i, j] > 0
        ) / weight_matrix_np.sum()

        return round(trophic_incoherence, 2)

    def log_result(self, time_step, trophic_incoherence, results_file):
        """
        Record Game_Time and Trophic Incoherence F(h) to the specified CSV file.
        """
        # Create a DataFrame containing game_time and F_h

        df = pd.DataFrame([[time_step, trophic_incoherence]], columns=["Game_Time", "F_h"])

        # If the file does not exist, write the column headers and data; otherwise append the data
        if not os.path.exists(results_file):
            df.to_csv(results_file, index=False)
        else:
            df.to_csv(results_file, mode='a', header=False, index=False)

    def plot_results(self):
        """
        Plot a comparison graph of Trophic Incoherence between filtered and unfiltered data.
        """
        # Read the result files for filtered and unfiltered data

        filtered_data = pd.read_csv(self.filtered_results_file)
        unfiltered_data = pd.read_csv(self.unfiltered_results_file)

        # Check if the data contains the necessary columns
        for data, label in [(filtered_data, "Filtered"), (unfiltered_data, "Unfiltered")]:
            if 'Game_Time' not in data.columns or 'F_h' not in data.columns:
                print(f"Data missing 'Game_Time' or 'F_h' columns: {label}")
                return

        plt.figure(figsize=(10, 5))

        # Draw a line for filtered data
        plt.plot(filtered_data['Game_Time'], filtered_data['F_h'],
                 marker='o', linestyle='-', color='b', label="Filtered")
        # Plotting a line for the unfiltered data
        #plt.plot(unfiltered_data['Game_Time'], unfiltered_data['F_h'],
        #        marker='x', linestyle='--', color='r', label="Unfiltered")

        plt.xlabel("Game Time (every 1000 steps)")
        plt.ylabel("Trophic Incoherence F(h)")
        plt.title("Comparison of Trophic Incoherence (Filtered vs. Unfiltered)")
        plt.legend()

        # Set the x-axis scale to every 1000 times
        max_game_time = max(filtered_data['Game_Time'].max(), unfiltered_data['Game_Time'].max())
        plt.xticks(np.arange(0, max_game_time + 10000, step=10000))

        plt.tight_layout()
        plt.grid(True)
        plt.savefig("trophic_incoherence_comparison.png")
        plt.show()


# Create initial food
# Create locked food
for _ in range(25):
    x, y = random.randint(50, 1050), random.randint(50, 800)
    locked_foods.append(Food(x, y, food_type="locked"))


# Create all_agent instance
# Create 10 all_agents
for init_agent_i in range(100):
    init_agent_x, init_agent_y = random.randint(50, 1050), random.randint(50, 800)
    gender = random.choice(['male', 'female'])
    agent = Agent(
        init_agent_x, init_agent_y, init_agent_i,
        random.randint(7, 8), gender,
        state=AgentState.IDLE
    )
    Agent.all_agents.append(agent)  # Add all_agent to the list


def free_pause_agent():
    """
    Releases all Agents that have been in PAUSE state for more than the specified time.
    """
    global paused_agents

    for ag in paused_agents[:]:  # Iterate over the replicas of paused_agents
        if ag.pause_start_time is not None and game_time - ag.pause_start_time > 3:
            print(f"[Timeout] Agent {ag.id} has been in PAUSE for too long. Resetting to IDLE.")
            ag.state = AgentState.IDLE
            ag.pause_start_time = None
            paused_agents.remove(ag)  # Remove from the paused_agents list


# Initialize AgentManager and generate matrix
agent_manager = AgentManager(agents=Agent.all_agents)
agent_manager.initialize_matrix_csv()
# Initialize filtered_agent_matrix.csv
output_filtered_matrix_path = "filtered_agent_matrix.csv"
agent_manager.initialize_filtered_matrix_csv(output_filtered_matrix_path)

# Main program call
analyzer = TrophicIncoherenceAnalyzer()
game_time = 0


while True:
    game_time += 1

    # Handling Events
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            pygame.quit()
            sys.exit()

    if game_time % 1 == 0:
        if game_time % 1 == 0:
            agent_manager.save_agents_to_csv()
            agent_manager.update_filtered_agent_matrix("agent_data.csv", "filtered_agent_matrix.csv")

            # Read CSV only once, improving performance
            try:
                agent_data_df = pd.read_csv("agent_data.csv")
            except Exception as e:
                print(f"Error loading agent_data.csv: {e}")
                agent_data_df = None  # Avoid NoneType access issues

            # Iterate through all agents and update their experience values
            if agent_data_df is not None:
                for agent in Agent.all_agents:
                    agent.update_experience_from_dataframe(agent_data_df)  # use DataFrame update

            total_energy = calculate_total_energy()
            if total_energy < 100:
                num_to_generate = random.randint(15, 16)
                generate_food(num_food=num_to_generate)

    # Print the game time every 100 loops
    if game_time % 500 == 0:
        analyzer = TrophicIncoherenceAnalyzer()
        # Calculate filtered and unfiltered Trophic Incoherence
        filtered_fh = analyzer.compute_trophic_incoherence(analyzer.filtered_file_path)
        unfiltered_fh = analyzer.compute_trophic_incoherence(analyzer.unfiltered_file_path)

        # save the outcome
        analyzer.log_result(game_time, filtered_fh, analyzer.filtered_results_file)
        analyzer.log_result(game_time, unfiltered_fh, analyzer.unfiltered_results_file)

        # Draw a comparison chart
        analyzer.plot_results()

    # Fill background color
    screen.fill(bg_color)

    # Check Agent status every 20 cycles
    if game_time % 20 == 0:
        for agent in Agent.all_agents:
            if agent.alive:
                agent.check_state()

                # Add the agent that enters the PAUSE state to paused_agents
                if (agent.state == AgentState.PAUSE and
                        agent not in paused_agents):
                    if agent.pause_start_time is None:  # Make sure to only log if it is not set
                        agent.pause_start_time = game_time
                    paused_agents.append(agent)

        update_active_agents()
        update_lambda_value()

    # Call the random death logic, which is executed every 300 loops
    if game_time % 300 == 0:
        random_death_with_priority()

    # Monitoring locked food
    monitor_locked_food = [food for food in locked_foods if food.is_locked]

    # Checking timed out food
    for food in monitor_locked_food:
        if game_time - food.lock_time > 50:  # If more than 50 cycles are not cleared
            locked_foods.remove(food)
            total_energy -= 5

    # Draw the village
    for village in villages:
        pygame.draw.circle(screen, (0, 0, 0), (village[0], village[1]), village[2])
        pygame.draw.circle(screen, (255, 255, 255), (village[0], village[1]), village[2] - 1)

    # Draw the final_ area
    for food in locked_foods:
        food.draw(screen)

    # Draw the all agents
    for agent in Agent.all_agents[:]:
        if agent.alive:
            agent.draw(screen)
            agent.update()

    # Render and display the number of surviving Agents
    alive_text = font.render(f"Alive Agents: {num_agent_alive}", True, (0, 0, 0))  # Black font
    screen.blit(alive_text, (screen_width - 200, screen_height - 50))  # Display in the lower right corner

    # Render and display lambda_value
    lambda_text = font.render(f"Lambda: {lambda_value:.2f}", True, (0, 0, 0))  # Black font
    screen.blit(lambda_text, (screen_width - 200, screen_height - 25))  # Display in the lower right corner

    pygame.display.flip()  # Update the display

    # Control the game update speed
    pygame.time.Clock().tick(300)


    if game_time >= args.max_time:
        print(f"[INFO] Reached game_time limit ({game_time}), stopping simulation.")
        save_data()     
        running = False
        break           
