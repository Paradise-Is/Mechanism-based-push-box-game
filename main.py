"""项目启动入口：仅解析启动参数并交给 game.app。"""
import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="机关联动推箱子开发骨架")
    parser.add_argument("--smoke-test", action="store_true", help="绘制一帧后退出以检查环境")
    args = parser.parse_args()
    from game.app import run

    run(smoke_test=args.smoke_test)


if __name__ == "__main__":
    main()
