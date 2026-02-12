import discord
from redbot.core import commands, Config
import random
import asyncio
import os
import asyncpg
import json
from datetime import datetime

class FootballSim(commands.Cog):
    """Advanced Football Match Simulator"""

    def __init__(self, bot):
        self.bot = bot
        self.config = Config.get_conf(self, identifier=1440962506796433519)
        self.db_url = os.getenv("DATABASE_URL")
        teams_path = os.path.join(os.path.dirname(__file__), "teams.json")
        if os.path.exists(teams_path):
            with open(teams_path, "r") as f:
                self.teams_data = json.load(f)
        else:
            self.teams_data = []

    async def get_db_conn(self):
        return await asyncpg.connect(self.db_url)

    def get_pitch_visual(self, minute, team1_flag, team2_flag):
        pitch_width = 15
        ball_pos = max(0, min(pitch_width - 1, int((minute % 90) / 90 * pitch_width)))
        line = ["—"] * pitch_width
        line[ball_pos] = "⚽"
        pitch_str = "".join(line)
        return f"**{team1_flag}**  `[{pitch_str}]`  **{team2_flag}**"

    def get_goal_event(self, team, other_team, minute, score1, score2, is_team1):
        # Implementation from bot.ts
        scorer = random.choice([p for p in team['players'] if p['position'] in ['FWD', 'MID']])
        opp_keeper = next((p for p in other_team['players'] if p['position'] == 'GK'), team['players'][0])
        
        current_score = score1 + 1 if is_team1 else score1
        other_score = score2 if is_team1 else score2 + 1
        
        is_equalizer = current_score == other_score
        is_go_ahead = (current_score > other_score) and (score1 <= score2 if is_team1 else score2 <= score1)
        
        prefix = ""
        if minute >= 85 and (is_equalizer or is_go_ahead):
            prefix = "🔥🔥 LAST MINUTE DRAMA! "
        elif is_equalizer:
            prefix = "🔄 EQUALIZER! "
        elif is_go_ahead:
            prefix = "💥 THEY TAKE THE LEAD! "
            
        return f"{prefix}⚽ GOAL! **{scorer['name']}** scores for {team['flag']} {team['name']}!"

    @commands.hybrid_command(name="simulate_match")
    async def simulate_match(self, ctx, team1_name: str, power1: int, team2_name: str, power2: int, pens: str = "no"):
        """Simulate a football match between two teams"""
        t1_data = next((t for t in self.teams_data if t['name'] == team1_name), None)
        t2_data = next((t for t in self.teams_data if t['name'] == team2_name), None)
        
        if not t1_data or not t2_data:
            return await ctx.send("One or both teams not found!")

        score1, score2 = 0, 0
        match_events = []
        
        embed = discord.Embed(title=f"⚽ {t1_data['flag']} {t1_data['name']} vs {t2_data['name']} {t2_data['flag']}", color=0x22c55e)
        status_text = "1st Half"
        pitch = self.get_pitch_visual(0, t1_data['flag'], t2_data['flag'])
        embed.description = f"**{status_text}**\n{pitch}\n\n⏳ *Waiting for action...*"
        
        embed.add_field(name=f"{t1_data['flag']} {t1_data['name']}", value="0", inline=True)
        embed.add_field(name="⏱️", value="0'", inline=True)
        embed.add_field(name=f"{t2_data['flag']} {t2_data['name']}", value="0", inline=True)
        
        odds_t1 = int((power1 / (power1 + power2)) * 100)
        odds_t2 = 100 - odds_t1
        embed.set_footer(text=f"📊 Odds: {t1_data['flag']} {odds_t1}% | Draw 10% | {t2_data['flag']} {odds_t2}%")
        
        msg = await ctx.send(embed=embed)
        
        # Real-time simulation loop
        for minute in range(1, 95):
            await asyncio.sleep(2)
            
            event = None
            # Goal logic based on power
            if random.random() < (0.01 + (power1/20000)):
                score1 += 1
                event = self.get_goal_event(t1_data, t2_data, minute, score1-1, score2, True)
            elif random.random() < (0.01 + (power2/20000)):
                score2 += 1
                event = self.get_goal_event(t2_data, t1_data, minute, score1, score2-1, False)
            
            if event:
                match_events.append(f"`{minute}'` {event}")
                
            status_text = "1st Half" if minute <= 45 else "2nd Half"
            pitch = self.get_pitch_visual(minute, t1_data['flag'], t2_data['flag'])
            display_events = "\n".join(match_events[-10:])
            
            embed.description = f"**{status_text}**\n{pitch}\n\n{display_events or '⏳ *Waiting for action...*'}"
            embed.set_field_at(0, name=f"{t1_data['flag']} {t1_data['name']}", value=str(score1), inline=True)
            embed.set_field_at(1, name="⏱️", value=f"{minute}'", inline=True)
            embed.set_field_at(2, name=f"{t2_data['flag']} {t2_data['name']}", value=str(score2), inline=True)
            
            await msg.edit(embed=embed)

        # Final Update
        conn = await self.get_db_conn()
        try:
            await conn.execute("INSERT INTO teams (name, matches_played, wins, draws, losses, goals_for, goals_against) VALUES ($1, 1, $2, $3, $4, $5, $6) ON CONFLICT (name) DO UPDATE SET matches_played = teams.matches_played + 1, wins = teams.wins + $2, draws = teams.draws + $3, losses = teams.losses + $4, goals_for = teams.goals_for + $5, goals_against = teams.goals_against + $6", 
                               t1_data['name'], 1 if score1 > score2 else 0, 1 if score1 == score2 else 0, 1 if score1 < score2 else 0, score1, score2)
            await conn.execute("INSERT INTO teams (name, matches_played, wins, draws, losses, goals_for, goals_against) VALUES ($1, 1, $2, $3, $4, $5, $6) ON CONFLICT (name) DO UPDATE SET matches_played = teams.matches_played + 1, wins = teams.wins + $2, draws = teams.draws + $3, losses = teams.losses + $4, goals_for = teams.goals_for + $5, goals_against = teams.goals_against + $6", 
                               t2_data['name'], 1 if score2 > score1 else 0, 1 if score2 == score1 else 0, 1 if score2 < score1 else 0, score2, score1)
        finally:
            await conn.close()
        
        embed.description = f"**FULL TIME**\n{pitch}\n\n{display_events}"
        await msg.edit(embed=embed)

    @commands.hybrid_command(name="leaderboard")
    async def leaderboard(self, ctx):
        """Show team rankings"""
        conn = await self.get_db_conn()
        try:
            rows = await conn.fetch("SELECT * FROM teams ORDER BY wins DESC, (goals_for - goals_against) DESC, goals_for DESC LIMIT 10")
            if not rows:
                return await ctx.send("No teams yet.")
            
            text = ""
            for i, row in enumerate(rows):
                flag = next((t['flag'] for t in self.teams_data if t['name'] == row['name']), "🏳️")
                gd = row['goals_for'] - row['goals_against']
                pts = row['wins'] * 3 + row['draws']
                text += f"{i+1}. {flag} **{row['name']}** | {row['matches_played']}MP | {pts}pts | GD: {gd:+}\n"
            
            embed = discord.Embed(title="🏆 Leaderboard", description=text, color=0xFFD700)
            await ctx.send(embed=embed)
        finally:
            await conn.close()

    @commands.is_owner()
    @commands.hybrid_command(name="reset")
    async def reset(self, ctx):
        """Reset all data (Owner only)"""
        conn = await self.get_db_conn()
        try:
            await conn.execute("DELETE FROM matches")
            await conn.execute("DELETE FROM teams")
            await ctx.send("✅ Database Reset! All data cleared.")
        finally:
            await conn.close()
