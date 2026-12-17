"""Interactive live observatory for Artificial Civilization v0.1.

Run: python observatory.py --seed 42 --interval 80
Requires: matplotlib, numpy. Close window to stop simulation.
"""
import argparse
from collections import deque
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Button, Slider, RadioButtons
from civilization.core import Config, World


def main():
    parser = argparse.ArgumentParser(description='Interactive Artificial Civilization observatory')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--agents', type=int, default=50)
    parser.add_argument('--width', type=int, default=64)
    parser.add_argument('--height', type=int, default=64)
    parser.add_argument('--interval', type=int, default=90, help='refresh interval in ms')
    parser.add_argument('--max-steps', type=int, default=100000)
    args = parser.parse_args()
    cfg = Config(seed=args.seed, initial_agents=args.agents, width=args.width, height=args.height, log_every=1)
    world = World(cfg)
    paused = [False]
    speed = [1]
    selected = [None]
    recent = deque(maxlen=800)
    last_event_count = [0]

    fig = plt.figure(figsize=(15, 9), facecolor='#111827')
    gs = fig.add_gridspec(3, 3, left=.05, right=.96, top=.91, bottom=.16,
                          width_ratios=[1.55, 1, 1], height_ratios=[1.1, 1, .85],
                          hspace=.36, wspace=.33)
    ax_map = fig.add_subplot(gs[:, 0])
    ax_pop = fig.add_subplot(gs[0, 1:])
    ax_social = fig.add_subplot(gs[1, 1:])
    ax_energy = fig.add_subplot(gs[2, 1:])
    axes = [ax_map, ax_pop, ax_social, ax_energy]
    for ax in axes:
        ax.set_facecolor('#1f2937')
        ax.tick_params(colors='#d1d5db', labelsize=9)
        for spine in ax.spines.values(): spine.set_color('#4b5563')
    fig.suptitle('ARTIFICIAL CIVILIZATION  |  LIVE OBSERVATORY', color='white', fontsize=17, fontweight='bold', y=.975)
    food_image = ax_map.imshow(np.array(world.food), cmap='YlGn', vmin=0, vmax=5,
                               origin='lower', interpolation='nearest')
    dots = ax_map.scatter([], [], s=26, c=[], cmap='plasma', vmin=0, vmax=1,
                          edgecolors='#f9fafb', linewidths=.22, picker=True)
    marker = ax_map.scatter([], [], s=180, facecolors='none', edgecolors='#22d3ee', linewidths=2)
    ax_map.set_title('World | color = sociality', color='white', fontsize=11)
    ax_map.set_xlim(-.5, cfg.width-.5); ax_map.set_ylim(-.5, cfg.height-.5)
    ax_map.set_xlabel('Click an agent to inspect', color='#9ca3af')
    ax_pop.set_title('Population and generation', color='white', fontsize=11)
    ax_social.set_title('Cumulative sharing and communication', color='white', fontsize=11)
    ax_energy.set_title('Mean energy and signal accuracy', color='white', fontsize=11)
    pop_line, = ax_pop.plot([], [], label='Population', color='#38bdf8', lw=2)
    gen_line, = ax_pop.plot([], [], label='Max generation', color='#fbbf24', lw=1.5)
    share_line, = ax_social.plot([], [], label='Share events', color='#4ade80', lw=2)
    signal_line, = ax_social.plot([], [], label='Signal sends', color='#c084fc', lw=2)
    energy_line, = ax_energy.plot([], [], label='Mean energy', color='#fb923c', lw=2)
    acc_line, = ax_energy.plot([], [], label='Accuracy x 100', color='#2dd4bf', lw=2)
    for ax in (ax_pop, ax_social, ax_energy):
        ax.legend(loc='upper left', fontsize=8, facecolor='#374151', labelcolor='white')
        ax.grid(alpha=.15)
    status = fig.text(.05, .112, '', color='#e5e7eb', fontsize=10)
    detail = fig.text(.05, .075, 'Click a dot to inspect an agent.', color='#93c5fd', fontsize=9)
    ax_pause = fig.add_axes([.05, .015, .105, .042])
    ax_reset = fig.add_axes([.17, .015, .105, .042])
    ax_speed = fig.add_axes([.40, .022, .30, .025])
    ax_mode = fig.add_axes([.76, .005, .20, .075], facecolor='#1f2937')
    btn_pause = Button(ax_pause, 'Pause', color='#d1d5db', hovercolor='#93c5fd')
    btn_reset = Button(ax_reset, 'Reset', color='#d1d5db', hovercolor='#93c5fd')
    slider = Slider(ax_speed, 'Steps/frame', 1, 30, valinit=1, valstep=1, color='#38bdf8')
    modes = RadioButtons(ax_mode, ('Sociality', 'Generation', 'Energy'), active=0)
    for label in modes.labels: label.set_color('white'); label.set_fontsize(8)

    def on_pause(_):
        paused[0] = not paused[0]
        btn_pause.label.set_text('Resume' if paused[0] else 'Pause')
    btn_pause.on_clicked(on_pause)

    def on_reset(_):
        nonlocal world
        world = World(cfg)
        selected[0] = None
        recent.clear()
        last_event_count[0] = 0
        refresh()
        fig.canvas.draw_idle()
    btn_reset.on_clicked(on_reset)

    def on_speed(value): speed[0] = int(value)
    slider.on_changed(on_speed)

    def on_pick(event):
        if event.artist is not dots or not len(event.ind): return
        agents = sorted(world.agents.values(), key=lambda a: a.id)
        index = int(event.ind[0])
        if index < len(agents): selected[0] = agents[index].id
        refresh(); fig.canvas.draw_idle()
    fig.canvas.mpl_connect('pick_event', on_pick)

    def refresh():
        agents = sorted(world.agents.values(), key=lambda a: a.id)
        food_image.set_data(np.asarray(world.food))
        if agents:
            dots.set_offsets(np.array([[a.x, a.y] for a in agents]))
            mode = modes.value_selected
            values = ([a.sociality for a in agents] if mode == 'Sociality' else
                      [a.generation for a in agents] if mode == 'Generation' else
                      [a.energy for a in agents])
            dots.set_array(np.asarray(values, dtype=float))
            dots.set_clim(0, max(1, max(values)))
        else:
            dots.set_offsets(np.empty((0, 2)))
            dots.set_array(np.array([]))
        a = world.agents.get(selected[0])
        marker.set_offsets(np.array([[a.x, a.y]]) if a else np.empty((0, 2)))
        if a:
            detail.set_text(f'Selected #{a.id} | age={a.age} | generation={a.generation} | parent={a.parent} | '
                            f'energy={a.energy:.1f} | sociality={a.sociality:.2f} | '
                            f'learned symbols={len(a.lexicon)} | Q entries={len(a.q)}')
        elif selected[0] is not None:
            detail.set_text(f'Agent #{selected[0]} is no longer alive. Select another agent.')
        else:
            detail.set_text('Click a dot to inspect an agent. Color selector is at bottom right.')
        hist = world.history
        x = [h['tick'] for h in hist]
        for line, key, factor in [(pop_line,'population',1),(gen_line,'max_generation',1),
                                  (share_line,'shares',1),(signal_line,'signals',1),
                                  (energy_line,'mean_energy',1),(acc_line,'signal_accuracy',100)]:
            line.set_data(x, [h[key]*factor for h in hist])
        for ax in (ax_pop, ax_social, ax_energy):
            ax.relim(); ax.autoscale_view()
            ax.set_xlim(0, max(10, world.tick))
        h = hist[-1]
        status.set_text(f"Tick {world.tick:,}  |  Alive {len(agents)}  |  Births {h['births']}  |  "
                        f"Deaths {h['deaths']}  |  Shares {h['shares']}  |  "
                        f"Signals {h['signals']}  |  Accuracy {h['signal_accuracy']:.1%}"
                        + ('  |  PAUSED' if paused[0] else ''))
        return [food_image, dots, marker, pop_line, gen_line, share_line, signal_line, energy_line, acc_line, status, detail]

    def animate(_):
        if not paused[0]:
            for _ in range(speed[0]):
                if world.tick >= args.max_steps or not world.agents:
                    paused[0] = True
                    btn_pause.label.set_text('Resume')
                    break
                world.step()
        return refresh()

    refresh()
    animation = FuncAnimation(fig, animate, interval=args.interval, blit=False, cache_frame_data=False)
    plt.show()
    return animation

if __name__ == '__main__':
    main()
