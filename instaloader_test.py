import instaloader
import json

def extract_instagram_info(username):
    """
    Extract Instagram account information including ID, name, bio, and account type.
    
    Args:
        username (str): Instagram username to extract info from
    
    Returns:
        dict: Dictionary containing account information
    """
    # Create an Instaloader instance
    loader = instaloader.Instaloader()
    
    try:
        # Load the profile
        profile = instaloader.Profile.from_username(loader.context, username)
        
        # Extract account information
        account_info = {
            'user_id': profile.userid,
            'username': profile.username,
            'full_name': profile.full_name,
            'bio': profile.biography,
            'account_type': 'Business' if profile.is_business_account else 'Personal',
            'is_verified': profile.is_verified,
            'is_private': profile.is_private,
            'followers': profile.followers,
            'following': profile.followees,
            'posts_count': profile.mediacount,
            'profile_pic_url': profile.profile_pic_url
        }
        
        return account_info
    
    except instaloader.exceptions.ProfileNotExistsException:
        return {'error': f'Profile "{username}" does not exist'}
    except instaloader.exceptions.ConnectionException:
        return {'error': 'Connection error. Check your internet connection'}
    except Exception as e:
        return {'error': f'An error occurred: {str(e)}'}


def main():
    # Example usage
    username = input("Enter Instagram username: ")
    
    print(f"\nFetching information for @{username}...\n")
    
    account_info = extract_instagram_info(username)
    
    if 'error' in account_info:
        print(f"Error: {account_info['error']}")
    else:
        print("=" * 50)
        print("INSTAGRAM ACCOUNT INFORMATION")
        print("=" * 50)
        print(f"User ID:       {account_info['user_id']}")
        print(f"Username:      @{account_info['username']}")
        print(f"Full Name:     {account_info['full_name']}")
        print(f"Bio:           {account_info['bio']}")
        print(f"Account Type:  {account_info['account_type']}")
        print(f"Verified:      {'Yes' if account_info['is_verified'] else 'No'}")
        print(f"Private:       {'Yes' if account_info['is_private'] else 'No'}")
        print(f"Followers:     {account_info['followers']:,}")
        print(f"Following:     {account_info['following']:,}")
        print(f"Posts:         {account_info['posts_count']:,}")
        print("=" * 50)
        
        # Optional: Save to JSON file
        save = input("\nSave to JSON file? (y/n): ")
        if save.lower() == 'y':
            filename = f"{username}_info.json"
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(account_info, f, indent=4, ensure_ascii=False)
            print(f"Information saved to {filename}")


if __name__ == "__main__":
    main()
