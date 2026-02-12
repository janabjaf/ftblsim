from .footballsim import FootballSim

async def setup(bot):
    await bot.add_cog(FootballSim(bot))
