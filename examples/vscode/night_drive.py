"""A small program to have on screen while the lyrics play. It prints a night sky; nothing else."""

import random

WIDTH, HEIGHT = 60, 12
SKY = ".  *    .      "


def star() -> str:
    return random.choice(SKY)


def skyline(seed: int) -> list[int]:
    city = random.Random(seed)
    return [city.randint(1, 5) for _ in range(WIDTH // 4)]


def draw(seed: int = 7) -> None:
    towers = skyline(seed)
    for row in range(HEIGHT, 0, -1):
        line = ""
        for tower in towers:
            line += "####" if tower >= row else "".join(star() for _ in range(4))
        print(line)


if __name__ == "__main__":
    draw()
