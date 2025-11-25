"""
Test script for project matchmaking functionality
"""
import sqlite3
from project_matchmaking import find_matching_projects, suggest_team_members, get_user_skills

def test_matchmaking():
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    # Get all users
    cursor.execute('SELECT id, username FROM users LIMIT 5')
    users = cursor.fetchall()
    
    print("=== Testing Project Matchmaking ===\n")
    
    for user in users:
        user_id, username = user
        print(f"\nUser: {username} (ID: {user_id})")
        
        # Get user skills
        skills = get_user_skills(user_id)
        print(f"Skills: {', '.join(skills) if skills else 'No skills'}")
        
        # Find matching projects
        matched_projects = find_matching_projects(user_id, limit=3)
        print(f"Matched Projects: {len(matched_projects)}")
        
        for project in matched_projects:
            print(f"  - {project['title']} ({project['match_score']}% match)")
            print(f"    Required: {project['required_skills']}")
    
    # Test team suggestions
    cursor.execute('SELECT id, title FROM projects LIMIT 3')
    projects = cursor.fetchall()
    
    print("\n\n=== Testing Team Member Suggestions ===\n")
    
    for project in projects:
        project_id, title = project
        print(f"\nProject: {title} (ID: {project_id})")
        
        suggestions = suggest_team_members(project_id, limit=3)
        print(f"Suggested Members: {len(suggestions)}")
        
        for suggestion in suggestions:
            print(f"  - {suggestion['full_name']} ({suggestion['match_score']}% match)")
            print(f"    Matched skills: {', '.join(suggestion['matched_skills'])}")
    
    conn.close()
    print("\n=== Test Complete ===")

if __name__ == '__main__':
    test_matchmaking()
