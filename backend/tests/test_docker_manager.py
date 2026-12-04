
from backend.services.docker_manager import DockerManager


def main():
    manager = DockerManager()

    print("\n========== CONTAINERS ==========")

    containers = manager.list_containers()

    for container in containers:
        print(f"""
        Name:   {container['name']}
        ID:     {container['id']}
        Status: {container['status']}
        Image:  {container['image']}
        """)

    print("========== TEST COMPLETE ==========")


if __name__ == "__main__":
    main()
