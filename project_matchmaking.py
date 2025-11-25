"""
AI-based Project Matchmaking Algorithm
Analyzes user skills and matches them with suitable projects
"""
import sqlite3
from typing import List, Dict, Tuple

def get_db_connection():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    return conn

def calculate_skill_match_score(user_skills: List[str], project_skills: List[str]) -> float:
    """Calculate match score between user skills and project requirements"""
    if not project_skills:
        return 0.0
    
    user_skills_lower = [s.lower().strip() for s in user_skills]
    project_skills_lower = [s.lower().strip() for s in project_skills]
    
    matched = sum(1 for skill in project_skills_lower if skill in user_skills_lower)
    return (matched / len(project_skills_lower)) * 100

def get_user_skills(user_id: int) -> List[str]:
    """Get all skills for a user"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT skill_name FROM skills WHERE user_id = ?', (user_id,))
    skills = [row['skill_name'] for row in cursor.fetchall()]
    conn.close()
    return skills

def find_matching_projects(user_id: int, limit: int = 10) -> List[Dict]:
    """Find projects that match user's skills"""
    user_skills = get_user_skills(user_id)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get all open projects that user hasn't joined
    cursor.execute('''
        SELECT p.*, u.username, u.full_name, u.profile_image,
               (SELECT COUNT(*) FROM project_members WHERE project_id = p.id) as members_count
        FROM projects p
        JOIN users u ON p.created_by = u.id
        WHERE p.status = 'open' 
        AND NOT EXISTS(SELECT 1 FROM project_members WHERE project_id = p.id AND user_id = ?)
        ORDER BY p.created_at DESC
    ''', (user_id,))
    
    projects = cursor.fetchall()
    conn.close()
    
    # Calculate match scores
    matched_projects = []
    for project in projects:
        project_skills = project['required_skills'].split(',') if project['required_skills'] else []
        match_score = calculate_skill_match_score(user_skills, project_skills)
        
        matched_projects.append({
            'id': project['id'],
            'title': project['title'],
            'description': project['description'],
            'required_skills': project['required_skills'],
            'status': project['status'],
            'created_by': project['created_by'],
            'creator_username': project['username'],
            'creator_name': project['full_name'],
            'creator_image': project['profile_image'],
            'members_count': project['members_count'],
            'max_members': project['max_members'],
            'match_score': round(match_score, 1),
            'created_at': project['created_at']
        })
    
    # Sort by match score
    matched_projects.sort(key=lambda x: x['match_score'], reverse=True)
    return matched_projects[:limit]

def suggest_team_members(project_id: int, limit: int = 10) -> List[Dict]:
    """Suggest users who match project requirements"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get project details
    cursor.execute('SELECT required_skills FROM projects WHERE id = ?', (project_id,))
    project = cursor.fetchone()
    if not project:
        conn.close()
        return []
    
    project_skills = project['required_skills'].split(',') if project['required_skills'] else []
    
    # Get users not in project
    cursor.execute('''
        SELECT u.id, u.username, u.full_name, u.profile_image
        FROM users u
        WHERE NOT EXISTS(SELECT 1 FROM project_members WHERE project_id = ? AND user_id = u.id)
    ''', (project_id,))
    
    users = cursor.fetchall()
    
    # Calculate match scores
    suggestions = []
    for user in users:
        user_skills = get_user_skills(user['id'])
        match_score = calculate_skill_match_score(user_skills, project_skills)
        
        if match_score > 0:
            suggestions.append({
                'id': user['id'],
                'username': user['username'],
                'full_name': user['full_name'],
                'profile_image': user['profile_image'],
                'match_score': round(match_score, 1),
                'matched_skills': [s for s in user_skills if s.lower() in [ps.lower().strip() for ps in project_skills]]
            })
    
    conn.close()
    
    # Sort by match score
    suggestions.sort(key=lambda x: x['match_score'], reverse=True)
    return suggestions[:limit]
