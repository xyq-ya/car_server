import pygame
import sys

def play_mp3(file_path):
    # 初始化pygame
    pygame.init()
    
    # 初始化音频模块
    pygame.mixer.init()
    
    try:
        # 加载MP3文件
        pygame.mixer.music.load(file_path)
        print(f"正在播放: {file_path}")
        
        # 播放音乐
        pygame.mixer.music.play()
        
        # 控制循环
        while True:
            print("\n当前操作: [P]暂停/[R]继续/[Q]停止退出")
            command = input("请输入命令: ").lower()
            
            if command == 'p':
                pygame.mixer.music.pause()
                print("已暂停")
            elif command == 'r':
                pygame.mixer.music.unpause()
                print("继续播放")
            elif command == 'q':
                pygame.mixer.music.stop()
                print("播放停止")
                break
            else:
                print("无效命令，请重新输入")
    
    except Exception as e:
        print(f"发生错误: {str(e)}")
    finally:
        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    mp3_file = "1266187847.mp3"
    play_mp3(mp3_file)