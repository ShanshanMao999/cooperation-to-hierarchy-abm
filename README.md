# MAS Hierarchical Simulation Model

This repository contains a dynamic agent-based simulation for exploring the emergence and collapse of social hierarchies in a resource-limited environment. It features cooperation, reproduction, reputation, and visualized simulation using `pygame`.

---

## 1. Setup and Initialization

### 1.1 Library Imports
The following libraries are required:
- `pygame`: For visualizing agents in a 2D environment
- `numpy`, `pandas`, `matplotlib`: For numerical computation and data analysis
- `csv`, `datetime`, `sys`, `os`: For file handling and runtime management

### 1.2 Random Seed
To ensure reproducibility across experiments, we fix the random seed:

```python
random.seed(1)
```

### 1.3 Pygame Initialization
To run the agent-based simulation with visual feedback, we initialize the `pygame` engine:

```python
pygame.init()
```
This sets up all necessary modules and prepares the environment for drawing agents, updating screens, and handling time-based events.

### 1.4 Window Settings and Color Scheme

We define the size of the simulation window, the font for on-screen text, and a color scheme to represent agent behavioral states:

```python
screen_width = 1100
screen_height = 850
font = pygame.font.Font(None, 24)
```

🎨 Agent Color Coding
Each agent's current behavior is represented by a distinct color, which helps visually monitor the dynamics of the system:

| Agent State              | Description                             | Color (RGB)             |
|--------------------------|------------------------------------------|--------------------------|
| `idle`                   | The agent is inactive/resting            | Light blue (200, 200, 255) |
| `moving_to_village`      | Moving toward a village (gray-blue)      | Grayish Lavender (150, 150, 200) |
| `reproducing`            | Engaged in reproduction                  | Soft blue (100, 150, 200) |
| `initiating_cooperation` | Trying to initiate cooperation           | Orange (255, 133, 51)    |
| `move_to_cooperation`    | Walking toward a cooperation target      | Light orange (255, 163, 102) |
| `cooperation`            | Currently in cooperation                 | Peach (255, 194, 153)    |
| `pause`                  | Paused (e.g., simulation paused)         | Gray (174, 174, 174)     |
| `dead`                   | Agent has died (invisible/inactive)      | White (255, 255, 255)    |

## 2. Environment and Simulation Space

### 2.1 Villages and Food Zones

The environment consists of multiple circular **villages** and rectangular **food zones**. Each village is defined by:

```python
villages = [
    (250, 200, 80),
    (250, 700, 80),
    (550, 425, 100),
    (800, 200, 80),
    (800, 700, 80)
]
# Format: (x, y, radius)
```

### 2.2 Display Window and Rendering

The simulation window is created using `pygame` double buffering for smoother rendering:

```python
screen = pygame.display.set_mode((screen_width, screen_height), pygame.DOUBLEBUF | pygame.HWSURFACE)
pygame.display.set_caption("Multi_agents Simulation")
```
### 2.3 Global State Variables

The simulation tracks all agents and system states using the following global variables:

- `active_agents`: All currently alive agents in the system
- `village_agents`: Agents grouped by village (used for local behaviors)
- `locked_foods`: Food items that are currently consumed/locked
- `paused_agents`: Agents that are in paused/debugging state
- `lambda_value`: A dynamic parameter controlling fertility & death rate
- `total_energy`: Summation of all food energy in the system

These containers are refreshed and updated dynamically at each simulation step.

### 2.4 Food Management System

The simulation distinguishes between two types of food sources:

- **Locked Foods**: Require cooperative effort from multiple agents to consume.
- **Unlocked Foods** *(reserved for future use)*: Can be consumed individually by agents.

A unified container `all_foods` is maintained to manage both types:

```python
locked_foods = []
unlocked_foods = []
all_foods = []  # Combined list: locked + unlocked (updated dynamically)
```
A helper function `update_all_foods` ensures that `all_foods` stays synchronized with current states，And function `update_total_energy` is automatically called prior to recalculating the total system energy. This design guarantees that agents always access the latest available food resources and that total energy calculations remain accurate.

### 2.5 Food Generation and Placement
The simulation includes a dynamic food generation mechanism to ensure continuous agent activity and resource competition.

-`Food Placement`: All food items are generated randomly within the screen boundaries but explicitly excluded from village areas. This spatial constraint ensures that agents must leave their home bases to acquire resources, promoting movement and interaction.

-`Village-Aware Check`: The function is_in_village(x, y) checks whether a candidate food position lies within any defined village zone. It prevents food from spawning inside cooperative or reproductive areas.

-`Generation Control`: Food generation is triggered when the total system energy drops below a defined threshold. The number of food items to generate is randomly determined within a specified range.

-`Placement Constraints`: A margin is defined to avoid placing food too close to screen edges. A maximum attempt limit is used to avoid infinite loops if the environment becomes too crowded.

-`Energy Update`: Upon each successful food generation, the total system energy (total_energy) is recalculated to maintain accurate system-wide tracking.

This mechanism ensures a balanced supply-demand cycle, influencing agent behavior and long-term system dynamics

### 2.6 Dynamic Lambda Update & Agent Mortality Mechanism

To maintain population balance and simulate environmental pressures, the model includes dynamic updates to the **lambda value** and a probabilistic **death mechanism** based on agent state and traits.

- `Lambda Update`: The function `update_lambda_value()` dynamically adjusts the global parameter `lambda_value`, which governs fertility and death probability. It combines three factors: current population size, agent estrus rate, and age rate. When the number of agents exceeds the environmental capacity, `lambda_value` decreases, reducing reproduction and increasing death risk.

- `Logistic Fertility Model`: A logistic function is used to simulate diminishing fertility returns as population approaches carrying capacity. This allows for smooth and biologically plausible regulation of birth rates.

- `Random Death Mechanism`: The function `random_death_with_priority()` selects 2–3 agents from the IDLE pool and marks them as dead based on a composite **death priority score**.

- `Priority Factors` include:
  - **Age Factor**: Very young (<3) or old (>40) agents are penalized.
  - **Energy Factor**: Agents with energy below 3 are more likely to die.
  - **Capability Rank**: Weaker agents (lower rank in capability) have a higher death score.

- `Composite Scoring`: All factors are normalized and combined to compute each agent’s risk. Agents with the highest composite scores are selected for removal.

This mechanism simulates natural selection pressure, prevents population explosion, and ensures that the environment's carrying capacity is respected during the simulation.
## 3. Food Class

The `Food` class defines the behavior and attributes of food items within the simulation. Two food types are supported: `locked` and `unlocked`.

### 3.1 Initialization and Attributes

Each food item is instantiated with a unique ID, spatial position `(x, y)`, and type:

- `id`: Unique identifier assigned upon creation
- `x, y`: Coordinates in the simulation space
- `type`: `"locked"` or `"unlocked"`

Food attributes depend on their type:

- 🔓 **Unlocked Food**:*(reserved for future use)*
  - Color: Light Red `(255, 180, 180)`
  - Radius: 7
  - Energy: 1 (can be consumed by a single agent)

- 🔒 **Locked Food**:
  - Color: Bright Red `(255, 100, 100)`
  - Radius: 10
  - Energy: 5 (requires multiple agents cooperating to consume)
  - `is_locked`: Marks whether the food is currently being used
  - `lock_time`: Timestamp when the food was locked
  - `locked_counter`: Tracks usage or lock duration

### 3.2 Drawing Behavior

Each food item is visually rendered as a filled circle. Size and color reflect the food type, helping agents and observers distinguish between resources.

### 3.3 Locking Mechanism

The locking system supports synchronized access to food resources:

- **`lock_food()`**: Marks the food as locked and records its lock time. Only applies to locked food.
- **`unlock_food()`**: Releases the food for reuse or cleanup, resetting its state.*(reserved for future use)*

This mechanism plays a central role in:
- Preventing resource contention
- Coordinating cooperation events
- Detecting long-term resource blockage (deadlock)


## 4. AgentStates Class

Each agent transitions between various behavioral states that govern their decision-making and mobility. The system tracks the following defined states:

- `IDLE`: Agent is resting or waiting for new instructions.
- `MOVING_TO_VILLAGE`: Agent is traveling toward a designated village.
- `REPRODUCING`: Agent is in the process of reproduction.
- `INITIATING_COOPERATION`: Agent is attempting to engage others in cooperation.
- `MOVE_TO_COOPERATION`: Agent is walking toward a selected cooperation target.
- `COOPERATION`: Agent is actively cooperating with teammates.
- `PAUSE`: Agent is paused for debugging or simulation control.
- `DEAD`: Agent has died and no longer participates in the simulation.

## 5. Agent Class

### 5.1 Attribute Definition

Each `Agent` is initialized with a set of core attributes that determine its identity, movement, energy state, learning ability, and cooperative behavior.

- `id`: Unique identifier for each agent
- `x`, `y`: Current spatial position on the screen
- `radius`: Visual radius used for rendering and interaction (default = 10)
- `gender`: Agent gender (used for reproduction logic)
- `energy`: The amount of energy the agent currently possesses
- `state`: Current behavioral state (default is `IDLE`); color is derived from this state
- `color`: The visual color mapped from agent state (see Section 1.4 for color coding)
- `alive`: Boolean indicator for whether the agent is still active in the system
- `age`: Time since the agent’s birth (used in reproduction & death decisions)
- `generation_count`: Tracks which generation the agent belongs to
- `parents_id`: Stores the ID(s) of the parent agents
- `target_locked_food`: The food this agent is currently pursuing
- `target_village`: The village it is targeting or assigned to
- `team_members`: List of cooperating agents in a joint task
- `pause_start_time`: Used to pause agent during debugging or certain transitions

#### Movement Parameters

- `min_speed`, `max_speed`: Bounds for randomly initializing movement speed (range: -10 to +10)
- `speed_x`, `speed_y`: Current movement speed in x/y direction (randomly initialized)
- `acceleration_x`, `acceleration_y`: Used for updating directionality (±1)

#### Capability and Learning

- `parameter_c`: Standard deviation for sampling agent capability (default = 0.05)
- `parameter_u`: Perturbation strength during reproduction (mutation range)
- `capability`: Sampled from
capability ~ 𝒩(100, parameter_c²)

- `experience`: Accumulated cooperative or leadership experience
- `alpha_score`: Combined evaluation:

![Alpha Score Formula](https://latex.codecogs.com/svg.image?\dpi{120}&space;\alpha_i(t)&space;=&space;\text{capability}_i&space;+&space;\text{experience}_i(t))


#### Cooperation and Communication

- `speaker`: Agents this one has spoken to
- `listeners`: Agents that have listened to this agent
- `allocation_ratios`: Energy distribution ratio among team members
- `time_speaker`, `time_listener`: Counters for role tracking in cooperation

#### Perception Lists

- `nearby_locked_food`: Visible locked food in agent's perception range
- `nearby_idle_agents`: Agents available for cooperation in vicinity
- `d`: A cooperation evaluation score used to compute allocation weights

### 5.2 Visual Representation

Each agent is displayed as a circle on the simulation canvas, with its current energy level shown as a number at the center. The color of the circle dynamically reflects the agent’s current state.

The drawing process uses `pygame`, and each update visually reflects changes in position, state, and energy, offering real-time feedback for analysis and debugging.

### 5.3 Internal State Updates

Each agent autonomously updates its internal state at every simulation tick, reflecting changes in energy, aging, and environment.

#### Update Pipeline

The agent's `update()` method coordinates a sequence of state-checking and behavior-switching steps:

1. **Energy and Age Dynamics**  
   - Agents gradually **lose energy** and **age** over time.
   - When energy depletes below 0, the agent transitions to the `DEAD` state.

2. **Environment Sensing**  
   - Agents periodically refresh their knowledge of nearby **locked food** and **idle agents**, enabling contextual decision-making.

3. **State Transition Logic**  
   Agent state is updated according to the following hierarchy:
   
   - **Dead Check**: If energy ≤ 0 or `alive=False`, agent state becomes `DEAD`.
   - **Reproduction Decision**: If energy > 10:
     - If far from village → `MOVING_TO_VILLAGE`
     - If inside village radius → `REPRODUCING`
   - **Cooperation Decision**: If energy < 10 and locked food is nearby:
     - If enough nearby idle agents (≥2) → `INITIATING_COOPERATION`
     - Otherwise → `IDLE`
   - **Fallback**: If no other conditions apply, agent defaults to `IDLE`.

4. **Visual State Feedback**  
   - Each state transition updates the agent's color according to the defined state-color mapping (see Section 5.2).

---

These updates ensure that each agent remains responsive to both its internal status and surrounding environment, supporting decentralized behavioral adaptation.

### 5.4 Motion & Navigation

Agents navigate the 2D environment by updating their position according to their current state. Movement is governed by both stochastic exploration and goal-directed behavior.

#### Movement Modes

1. **Idle Movement**  
   When agents are in the `IDLE` state, they engage in random walk behavior:
   - Speeds are dynamically adjusted with acceleration while respecting predefined min/max bounds.
   - Agents bounce off environment boundaries (window edges), reversing direction upon collision.
   - Position and color are updated continuously.

2. **Directed Movement**  
   For purposeful transitions, agents move toward specific targets using normalized vectors:
   - `MOVING_TO_VILLAGE`: Head toward the nearest village if energy is sufficient.
   - `MOVE_TO_COOPERATION`: Head toward a locked food source to initiate cooperation.
   - `PAUSE`: Temporarily wait near the target for team coordination.
   - `COOPERATION`: Engage in collaborative tasks.
   - `REPRODUCING`: Once inside village radius, attempt to reproduce.

3. **Motion Control Structure**  
   The core method `move()` routes control based on state:
   - Each state triggers a corresponding motion logic.
   - Transitions are continuously evaluated using `check_state()`.

#### Navigation Logic

Movement toward a target point \((x_t, y_t)\) is computed via vector normalization:

![Velocity Equation](https://latex.codecogs.com/svg.image?\dpi{120}&space;\vec{v}&space;=&space;\frac{(x_t&space;-&space;x_i,\,&space;y_t&space;-&space;y_i)}{\|x_t&space;-&space;x_i,\,&space;y_t&space;-&space;y_i\|}&space;\times&space;\text{speed})

This ensures consistent travel toward objectives regardless of distance.


This dynamic navigation mechanism enables agents to exhibit both autonomous exploration and goal-oriented behaviors, depending on their internal state and environment context.

### 5.5 Cooperation Logic

This section defines how agents cooperate to consume **locked food**, which requires multiple participants. Cooperation proceeds through a sequence of actions involving **detection, team formation, movement**, and **execution**.

---

#### 🔍 1. Detect Nearby Targets

Each agent continuously scans the surrounding area to identify:
- Nearby **idle agents** within a radius of 100 pixels.
- Nearby **locked food items** within 70 pixels that are either *unlocked* or already targeted by the agent.

---

#### 👥 2. Team Formation

When an agent's energy drops below the cooperation threshold (typically `energy < 10`) and nearby locked food is detected, the agent initiates cooperation by selecting **two nearby idle agents** as team members. The selection process follows these rules:

- Only agents with state `IDLE` and within a 100-pixel radius are considered.
- The initiating agent uses random sampling to select two distinct agents from the eligible pool:

![Team Selection](https://latex.codecogs.com/svg.image?\dpi{120}&space;\text{Team}_{\text{selected}}%20=%20\{a_i,%20a_j\}%20\subset%20\mathcal{N}_{\text{idle}}%20\quad%20\text{where}%20i%20\ne%20j)

- The full cooperative team is:

![Team Total](https://latex.codecogs.com/svg.image?\dpi{120}&space;\text{Team}_{\text{total}}%20=%20\{a_0\}%20\cup%20\text{Team}_{\text{selected}}%20=%20\{a_0,%20a_i,%20a_j\})

Here, `a₀` is the **initiating agent**, and `𝒩_idle` represents the nearby idle agents detected.

- Once selected, all agents in `Team_total`:
  - Share the same `target_locked_food`
  - Change their state to `MOVE_TO_COOPERATION`
  - Record each other in their local `team_members` list

Agents not selected are reset to `IDLE`, and their `target_locked_food` is cleared.


#### 🚶 3. Moving to Target

Each team member moves toward the common `target_locked_food`. Upon arrival:
- Their state changes to `PAUSE`.
- If **all team members** are in `PAUSE`, they transition together to `COOPERATION`.

If some team members wander away or die, the cooperation is **aborted**, and everyone resets.

---

#### 🤝 4. Executing Cooperation

Once all team members:
- are **alive** and
- are in the `COOPERATION` state,

then the **cooperation logic** is executed. This involves:
- Selecting a `speaker` and two `listeners`.
- Performing energy allocation and food consumption.
- Triggering post-task updates (see Section 5.6).

If conditions are not met, agents continue to wait or reset accordingly.

---

#### ♻️ 5. Reset Conditions

Cooperation can reset under the following conditions:
- Food is no longer valid or unlocked.
- Any agent dies or becomes unavailable.
- Inconsistent `target_locked_food` among team members.

Resetting clears:
- `target_locked_food`
- `team_members`
- `speaker` and `listeners`
- Agent state (set back to `IDLE`)

---

#### ⚠️ Notes

- Agents store their cooperative group locally in `self.team_members`.
- The cooperation process is decentralized: any agent can initiate it.
- Agents use `self.pause_start_time` to synchronize timing during pauses.

---

##### Illustration of Cooperative Agent State Transitions:

```text
IDLE → INITIATING_COOPERATION → MOVE_TO_COOPERATION → PAUSE → COOPERATION → (task complete) → IDLE
```

## 5.6 Role Assignment & Resource Distribution

When all three agents reach the locked food and enter the `COOPERATION` state, a structured negotiation process begins. This phase determines:

- The **speaker**: who leads the cooperation
- The **listeners**: who follow
- The **resource distribution ratio** among all team members

This mechanism models **social hierarchy formation** and **ability-based allocation**.

---

### 🧠 1. Speaker Selection via Softmax

The probability of an agent \( a_i \) becoming the **speaker** is determined by their `alpha_score`, using a softmax function:

![Softmax Speaker Selection](https://latex.codecogs.com/svg.image?\dpi{120}&space;P_i%20=%20\frac{e^{\beta%20\alpha_i}}{\sum_{j}e^{\beta%20\alpha_j}})

Where:
- \( \alpha_i \) is the ability score of agent \( i \)
- \( \beta \) controls the sharpness of preference (default is 5)

The agent with higher \( \alpha \) has a higher chance of becoming the speaker.

---

### 🔢 2. Role-Based Confidence Score \( d \)

Once the speaker is selected, each agent’s **decision confidence** \( d_i \) is computed based on their **rank percentile** within the group.

- **Speaker's confidence**:
  
  ![Speaker d](https://latex.codecogs.com/svg.image?\dpi{120}&space;d_{\text{speaker}}%20=%200.5%20+%200.5%20\times%20\text{percentile})

- **Listeners' confidence**:

  ![Listener d](https://latex.codecogs.com/svg.image?\dpi{120}&space;d_{\text{listener}}%20=%200.5%20\times%20\text{percentile})

This reflects a hierarchical bias where higher-ranked individuals exhibit more assertive influence.

---

### ⚖️ 3. Final Resource Weighting \( d_{\text{final}} \)

A **global cooperation coefficient** \( d_{\text{final}} \) is calculated using the speaker’s advantage over listeners:

![d_final](https://latex.codecogs.com/svg.image?\dpi{120}&space;d_{\text{final}}%20=%201%20+%20\frac{1}{N}%20\sum_{l}\left[(\alpha_s%20-%20\alpha_l)(d_s%20-%20d_l)\right])

Where:
- \(  \alpha_s \) is the speaker’s ability
- \( d_s \) is the speaker’s confidence
- \( \alpha_l, d_l \) are the listener’s ability and confidence

This term adjusts allocation bias in favor of stronger speakers.

---

### 🧪 4. Energy Allocation Ratio

The resource allocation for each agent is computed as:

![Allocation Ratio](https://latex.codecogs.com/svg.image?\dpi{120}&space;R_i%20=%20\frac{1%20+%20d_{\text{final}}%20\times%20\alpha_i}{\sum_{j}(1%20+%20d_{\text{final}}%20\times%20\alpha_j)})

This ensures that **agents with higher ability receive more energy**, reinforcing meritocratic hierarchy.

---

### 🔄 5. Execution and Reset

Once energy is distributed:
- The `target_locked_food` is **removed**
- The `agent weight matrix` is updated (see Section 5.7)
- Agents reset their cooperation states and return to `IDLE` or re-evaluate their needs

---

### 📌 Summary

| Step | Process                     | Driven By                         |
|------|-----------------------------|------------------------------------|
| 1    | Speaker selection           | Softmax over alpha\_score          |
| 2    | Role confidence (d values)  | Percentile rank                    |
| 3    | Compute \( d_{\text{final}} \)  | Speaker-listener ability gap       |
| 4    | Resource allocation         | Proportional to \( \alpha_i \) and \( d_{\text{final}} \) |
| 5    | Reset & cleanup             | Finish cooperation and prepare for next task |

## 5.7 Reproduction & Lineage

Reproduction is triggered when an agent enters the `REPRODUCING` state and reaches a village. This process simulates biologically-inspired mating, inheritance, and evolutionary mutation.

---

### 🧬 1. Breeding Pair Matching

Within the village, an agent identifies **breeding candidates** that:
- Are in `REPRODUCING` state,
- Belong to the opposite gender,
- Are in the same target village.

If such a partner is found, a couple forms and proceeds with offspring generation.

---

### 📊 2. Birth Quantity Based on Rank

The number of children is determined by the **alpha_score percentile ranking** of each parent:

- If either parent ranks **below the median**:
  
  → **Base children = 2**

- Otherwise:

  → **Base children = 1**

This reflects a **natural selection principle**: weaker individuals tend to reproduce more, possibly as a compensatory strategy.

The final number of children also depends on the current `λ` (lambda) fertility rate, dynamically updated by environment and system capacity:


num_children=min(base, max(0, ⌊N(2.2, 1)×λ⌋))


### 🍼 3. Inheritance of Capability

Each child inherits **capability** from parents using a weighted combination:

![Capability](https://latex.codecogs.com/svg.image?\dpi{120}&space;\text{capability}_{\text{child}}%20=%200.9%20\times%20\max(C_1,%20C_2)%20+%200.1%20\times%20\text{avg}(C_1,%20C_2))

Where:
- \( C_1, C_2 \) are the parents’ capabilities

A **mutation** may also occur with small probability (20%), following a Gaussian distribution:

![Mutation](https://latex.codecogs.com/svg.image?\dpi{120}&space;\text{mutation}%20\sim%20\mathcal{N}(0,%20u))

Where \( u \) is the mutation perturbation strength.

---

### 🧠 4. Inherited Skills via Parental Speaker Role

Each child’s **acquired_skills** is computed based on the historical speaker time of both parents:

child_skill= 1/2 (parent1.time_speaker+parent2.time_speaker)

This introduces a **social learning inheritance mechanism**, modeling prestige transmission.

---

### 🔁 5. Lifecycle Loop

After reproduction:
- Parents lose energy proportionally to offspring count
- They are ejected from the village with random motion
- Newborn agents are assigned:
  - A unique ID
  - Inherited `capability` and `alpha_score`
  - Generation number \( G + 1 \)

The offspring immediately join the main agent pool and can evolve through the system like any other agent.

---

### 🌱 Summary

| Step | Process                     | Logic Origin                     |
|------|-----------------------------|----------------------------------|
| 1    | Partner selection           | Gender & village match           |
| 2    | Birth quantity              | Alpha ranking & lambda fertility |
| 3    | Capability inheritance      | Max-dominant + avg blend         |
| 4    | Mutation                    | Gaussian with parameter \( u \)  |
| 5    | Skill inheritance           | Parental speaker time            |

## 5.8 Learning & Memory

This section introduces the **elite learning mechanism** through which agents accumulate experience based on their participation in communication — particularly their frequency of acting as **speakers**. This reflects a minimal model of **social prestige learning** and **reinforcement from role dominance**.

---

### 📊 1. Data-Driven Update

Agent memory is updated by parsing a global interaction record stored in a `pandas.DataFrame`, typically pre-loaded from `agent_data.csv`. Each agent checks:

- If its ID is present
- Its total number of interactions:  
  `time_speaker + time_listener`
- If the total is **less than 150**, the agent is deemed **inactive** and disqualified from gaining experience.

---

### 🧠 2. Speaker Dominance Threshold

Agents qualify for experience updates **only** when their speaker-to-total-interaction ratio exceeds a predefined threshold:

![ratio_speaker](https://latex.codecogs.com/svg.image?\dpi{120}&space;\mathrm{ratio}_{\mathrm{speaker}}%20=%20\frac{\mathrm{time}_{\mathrm{speaker}}}{\mathrm{time}_{\mathrm{speaker}}%20+%20\mathrm{time}_{\mathrm{listener}}})


Let:

- \( T_s \): total speaker time  
- \( T_l \): total listener time  
- Threshold = \( \theta = 0.7 \)

Only when:

![condition](https://latex.codecogs.com/svg.image?\dpi{120}&space;\frac{T_s}{T_s&plus;T_l}%20>%200.7)

does the agent earn an experience reward.

---

### 🌟 3. Elite Experience Reward

The experience gained is proportional to how much the speaker ratio exceeds the threshold:

![gain](https://latex.codecogs.com/svg.image?\dpi{120}&space;\mathrm{gain}_{\mathrm{exp}}%20=%20\eta%20\times%20(\mathrm{ratio}_{\mathrm{speaker}}-0.7))


Where:

- \( \eta = 0.002 \) is the base reward factor
- \( \text{experience} \) is **accumulated additively**, but capped by the agent’s innate ability

---

### ⛔ 4. Experience Capping

To prevent run-away learning and overfitting by elite agents, the total experience gain is capped at **10% of innate capability**:

![cap](https://latex.codecogs.com/svg.image?\dpi{120}&space;\text{experience}_{\text{max}}%20=%200.1%20\times%20\text{capability})

This ensures even dominant agents remain within realistic adaptation boundaries.

---

### 🧮 5. Ability = Capability + Experience

Finally, the updated `alpha_score` of an agent is calculated as:

![alpha](https://latex.codecogs.com/svg.image?\dpi{120}&space;\alpha_i(t)&space;=&space;\text{capability}_i&space;&plus;&space;\text{experience}_i)

> *Note: In some experiments, the experience term is temporarily turned off (multiplied by 0) to isolate initial ability dynamics.*

---

### Summary Table

| Step | Condition | Operation |
|------|-----------|-----------|
| 1    | Agent appears in DataFrame | Retrieve interaction record |
| 2    | Total interactions ≥ 150   | Consider for experience |
| 3    | Speaker ratio > 0.7        | Apply reward formula |
| 4    | Enforce cap                | At 10% of capability |
| 5    | Update `alpha_score`       | Ability = capability + experience |

---

This elite learning strategy reflects **prestige-based skill inheritance**, reinforcing those agents who consistently **lead cooperative interactions**.

## 5.9 Termination & Utility Functions

This section includes two fundamental types of functions:

- **Termination logic** for agents (e.g., starvation or death)
- **Core utility functions** such as distance calculation and Softmax-based selection

---

### ☠️ Agent Termination

Agents are considered **dead** when their energy falls below 0. This is handled using:

```python
def die(self):
    self.alive = False
    print(f"Agent {self.id} has died (age: {self.age}, energy: {self.energy}).")
```

Once called:

- `self.alive = False` marks the agent as deceased
- Other agents will ignore this agent in further interaction rounds
- Optionally, the agent can be recorded into a death-tracking file (commented out in base version)

---

### 📏 Euclidean Distance

A helper method for geometric calculations between the agent’s current position and a

# 6. AgentManager: Agent Coordination & Interaction Tracking

The `AgentManager` module serves as the central coordinator responsible for maintaining the dynamic records of agent relationships, behaviors, and system-level interaction matrices. It ensures that cooperation histories and individual records are continuously updated and stored for post-analysis and system feedback.

---

## 6.1 Module Role

The core responsibilities of `AgentManager` include:

- Initializing and updating the **agent cooperation matrix** (speaker-listener relationships).
- Dynamically **registering newly born agents** and adding them to the interaction graph.
- Exporting and maintaining a **CSV file** containing the status of all agents.
- Supporting filtering of the matrix to reflect only **currently alive agents**.

---

## 6.2 Matrix Structure and Initialization

A square matrix of size *N × N* is maintained, where:

- Each **row** represents a listener agent.
- Each **column** represents a speaker agent.
- Each cell stores the **weight** (frequency) of interactions.

The first row and column of the CSV matrix store the agent IDs, forming labeled axes.

At the start of the simulation (or when a new matrix is required), the matrix is initialized with all weights set to 0. This forms the foundation of the agent recommendation network.

---

## 6.3 Agent Registration and Expansion

When a new agent is born (see Section 5.7), `AgentManager`:

1. Assigns the agent a unique ID.
2. Appends its ID to both the horizontal and vertical axes of the matrix.
3. Ensures the matrix expands dynamically, preserving previous values and adding zeros where necessary.

This allows the system to grow over time without compromising past cooperation records.

---

## 6.4 Updating Interaction Weights

After a cooperation occurs, the matrix is updated to reflect the influence relationship between speaker and listeners.

Each cooperation incrementally increases the value in the corresponding cell of the matrix by +1:

- If Agent A is the speaker and Agent B is the listener, the value at cell *(B, A)* is incremented.

This process builds a weighted, directed graph of influence relationships.  
Optionally, decay mechanisms (e.g., exponential decay using a coefficient δ) can be introduced to emphasize recent interactions.

---

## 6.5 Exporting Agent States

The system periodically exports the state of all agents to a CSV file (`agent_data.csv`). This snapshot includes:

- Agent ID  
- Whether the agent is alive  
- Number of times the agent became a speaker  
- Number of times the agent became a listener  
- Inherited capability  
- Gained experience  
- Calculated alpha score (capability + experience)  
- Acquired skills (optional)  
- Age

These exported files enable downstream analysis, statistical evaluations, and visualization of emergent dynamics in the population.

---

## 6.6 Filtered Matrix for Alive Agents

To analyze only the active population, a **filtered matrix** is constructed by:

1. Reading the full matrix.
2. Checking agent alive status from the exported data file.
3. Removing rows and columns associated with dead agents.
4. Saving a new matrix file (`filtered_agent_matrix.csv`) representing the current social network of living agents.

This filtered structure is crucial for evaluating emergent order, such as computing **trophic incoherence** or other network-based metrics.

---

## 6.7 Summary

The `AgentManager` enables persistent tracking, learning, and influence propagation across the agent society. It forms the memory infrastructure of the system by:

- Preserving long-term cooperation history  
- Adapting to dynamic population changes  
- Supporting reproducible statistical analysis  

Its modular and CSV-based implementation makes it easy to scale and integrate into other ABM or MAS systems.

# 7. Trophic Incoherence Analysis

The `TrophicIncoherenceAnalyzer` module is responsible for quantifying the **hierarchical coherence** of the agent interaction network using the **Trophic Incoherence Metric** \( F(h) \). This measure reflects how well-ordered or noisy the cooperation structure is over time.

---

## 7.1 Purpose of Trophic Incoherence

Trophic incoherence is used to evaluate the **degree of order** in directed networks. In a perfectly hierarchical system (like a food chain), agents consistently transmit influence from higher to lower levels. High incoherence indicates cycles or feedback loops that violate this order.

We measure this using a weighted directed adjacency matrix constructed from cooperation interactions (i.e., speaker-to-listener records). Two versions are tracked:

- **Filtered matrix**: Only living agents are considered  
- **Unfiltered matrix**: All historical agents are considered

---

## 7.2 Matrix Representation

The input matrix is a square CSV file where:
- Rows = listener agents
- Columns = speaker agents
- Cell (i, j) = number of times agent j was the speaker and agent i was the listener

This matrix is used to build a **weighted directed graph** for analysis.

---

## 7.3 Mathematical Process

The following quantities are computed for each agent \( i \):

- **In-weight**: Total incoming influence
- **Out-weight**: Total outgoing influence
- **Net flow vector** \( \vec{v} \):  
  ![v_i = \sum_j w_{ji} - \sum_j w_{ij}](https://latex.codecogs.com/png.image?\dpi{120}&space;v_i%20=%20\sum_j%20w_{ji}%20-%20\sum_j%20w_{ij})

- **Total flow** \( u_i \):  
  ![u_i = \sum_j w_{ji} + \sum_j w_{ij}](https://latex.codecogs.com/png.image?\dpi{120}&space;u_i%20=%20\sum_j%20w_{ji}%20+%20\sum_j%20w_{ij})

We solve for **trophic levels** \( h_i \) by solving the linear equation:  
  ![L \cdot \vec{h} = \vec{v}](https://latex.codecogs.com/png.image?\dpi{120}&space;L%20\cdot%20\vec{h}%20=%20\vec{v})

Where \( L \) is the Laplacian matrix:
  ![L = U - W - W^T](https://latex.codecogs.com/png.image?\dpi{120}&space;L%20=%20U%20-%20W%20-%20W^T)

---

## 7.4 Trophic Incoherence Formula

Once \( h_i \) values are computed, **Trophic Incoherence** is calculated as:

  ![F(h) = \frac{1}{\sum w_{ij}} \sum_{i,j} w_{ij} (h_j - h_i - 1)^2](https://latex.codecogs.com/png.image?\dpi{120}&space;F(h)%20=%20\frac{1}{\sum%20w_{ij}}%20\sum_{i,j}%20w_{ij}%20(h_j%20-%20h_i%20-%201)^2)

This penalizes deviations from the expected difference of 1 between adjacent trophic levels.

---

## 7.5 Output Results

The following CSV outputs are produced:

- `filtered_trophic_incoherence_results.csv`  
- `unfiltered_trophic_incoherence_results.csv`

Each row contains:
- `Game_Time`: Simulation step (e.g., every 1000 steps)
- `F_h`: Trophic incoherence at that time

---

## 7.6 Visualization

A comparative plot is generated to contrast the filtered vs. unfiltered \( F(h) \) values over time:

- X-axis: Game Time  
- Y-axis: Trophic Incoherence \( F(h) \)  
- Blue line: Filtered agents (alive only)  
- Red dashed line: Full agent population

This allows researchers to observe how **hierarchy emergence or collapse** evolves dynamically under different experimental conditions.

---

## 7.7 Summary

The `TrophicIncoherenceAnalyzer` serves as a structural evaluation tool that:

- Measures order/disorder in the agent influence network
- Distinguishes between temporary and persistent hierarchy
- Supports comparison across experiments (e.g., different mutation strengths, deception levels)

The \( F(h) \) metric is central to understanding **emergent social organization** in complex multi-agent systems.


# 8. Main Simulation Loop

The core engine of the system is driven by a continuous time-stepped simulation loop, orchestrating agent behavior, food generation, trophic analysis, and system updates. This section outlines the initialization process and recurring operations that govern the emergent social dynamics of the MAS environment.

---

## 8.1 Initialization Phase

At the start of the simulation:

- **25 locked food resources** are generated and scattered across the environment. These require cooperation for consumption.
- **100 agents** are initialized with random positions and genders, and added to the global list `Agent.all_agents`.
- An instance of `AgentManager` is created to manage all agents and initialize the interaction matrix.
- The trophic incoherence analyzer is instantiated, and `filtered_agent_matrix.csv` is initialized for real-time hierarchy evaluation.

---

## 8.2 Main Loop Structure

The simulation loop advances in discrete **game time steps**:

### A. Global Time Increment
- `game_time` is incremented by 1 each loop to track simulation progress.

---

### B. System Maintenance Tasks

At fixed intervals, the following system-level tasks are triggered:

| Interval         | Task                                                                 |
|------------------|----------------------------------------------------------------------|
| Every step       | Save agent data, update filtered matrix, and compute total food energy. |
| Every 10 steps   | Detect deadlocked food resources.                                    |
| Every 20 steps   | Agents check their state and transition if necessary.                |
| Every 300 steps  | Agents may die probabilistically.                                    |
| Every 500 steps  | Trophic Incoherence \( F(h) \) is computed and plotted.              |

---

## 8.3 Agent State & Deadlock Handling

### - Agent State Check
Every 20 steps, each **alive** agent executes `check_state()` to potentially change its behavior (e.g., seek food, cooperate, pause).

If an agent remains in the `PAUSE` state for more than **3 steps**, it is forcibly reset to `IDLE`.

### - Food Deadlock Resolution
Locked food without any targeting agent for more than **50 steps** is removed from the simulation to prevent stalling.

---

## 8.4 Experience & CSV Updates

Every cycle, the system:
- Saves agent attributes (e.g., experience, alpha score) to `agent_data.csv`.
- Updates `filtered_agent_matrix.csv` to retain only **alive** agents.
- Invokes `Agent.update_experience_from_dataframe()` to align in-memory agents with latest CSV-stored experience.

---

## 8.5 Trophic Incoherence Analysis

Every **500 steps**, the simulation computes and compares:

- **Filtered \( F(h) \)**: Only among currently alive agents
- **Unfiltered \( F(h) \)**: Includes full historical agent network

These values are logged to their respective CSV files and plotted.  
The formula used is:

![F(h) = \frac{1}{\sum w_{ij}} \sum_{i,j} w_{ij} (h_j - h_i - 1)^2](https://latex.codecogs.com/png.image?\dpi{120}&space;F(h)%20=%20\frac{1}{\sum%20w_{ij}}%20\sum_{i,j}%20w_{ij}%20(h_j%20-%20h_i%20-%201)^2)

---

## 8.6 Visual Rendering

Each frame includes:

- **Agent drawing**: Colored by state
- **Food drawing**: Deadlocked food outlined in red
- **Village drawing**: Persistent map markers
- **Text overlays**: Current number of living agents and the `λ` (lambda) value

---

## 8.7 Dynamic Parameters

| Variable        | Description                                               |
|----------------|-----------------------------------------------------------|
| `total_energy` | Sum of energy from both locked and unlocked food items.   |
| `lambda_value` | Reflects environment-driven reproduction and death rates. |
| `num_agent_alive` | Total count of agents currently alive in the system.     |

---

## 8.8 Simulation Timing

The loop is capped at **300 FPS** using Pygame’s `Clock.tick()` to ensure smooth performance and control over step granularity.

---

## 8.9 Summary

The main simulation loop integrates:

- **Agent-environment interaction**
- **Adaptive behavior switching**
- **Cooperation tracking**
- **Data persistence and analytics**

Through this architecture, the model simulates the **emergence, maintenance, and collapse** of social hierarchy in a dynamic artificial life system.




